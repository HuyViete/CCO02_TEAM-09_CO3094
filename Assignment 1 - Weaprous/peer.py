import argparse
import json
import os
import socket

from daemon.weaprous import WeApRous
from daemon.request import Request
from daemon.response import Response

TRACKER_IP = '192.168.56.103'
TRACKER_PORT = 8080 

TRACKER_HOST = 'app2.local'

app = WeApRous()

# Global variable to store this peer's info (set when running main)
MY_IP = '0.0.0.0'
MY_PORT = 0 
MY_NAME = "Unknown"
MY_SESSION_ID = None

# Store chat history: { "PeerName": [ {"sender": "Me", "msg": "hi"}, ... ] }
CHAT_HISTORY = {}

def get_local_ip():
    """
    Get the actual LAN IP of the machine (instead of 127.0.0.1) to send to Tracker.
    """
    try:
        # Create dummy socket to connect out to get interface IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

def add_to_history(peer_name, sender, msg):
    if peer_name not in CHAT_HISTORY:
        CHAT_HISTORY[peer_name] = []
    CHAT_HISTORY[peer_name].append({"sender": sender, "msg": msg})

def send_http_packet(ip, port, method, path, body="", host_header=None, cookie=None):
    req = Request()
    req.method = method
    req.path = path
    
    final_host = host_header if host_header else f"{ip}:{port}"
    
    req.headers = {
        "Host": final_host,
        "Content-Type": "application/x-www-form-urlencoded"
    }
    if cookie:
        if '=' in cookie:
            req.headers["Cookie"] = cookie
        else:
            req.headers["Cookie"] = f"sessionid={cookie}"
        
    req.body = body

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3)
        s.connect((ip, int(port)))
        s.sendall(req.to_bytes())

        # Nhận phản hồi
        data = b""
        while True:
            chunk = s.recv(4096)
            if not chunk: break
            data += chunk
        s.close()

        resp = Response()
        resp.parse_from_bytes(data)
        return resp
    except Exception as e:
        print(f"[Error] Sending to {ip}:{port} failed: {e}")
        return None

@app.route('/login', methods=['POST'])
def login_handler(headers, body):
    data = {}
    if body:
        for pair in body.split('&'):
            if '=' in pair:
                k, v = pair.split('=', 1)
                data[k] = v

    username = data.get('username', 'User')
    password = data.get('password')

    print(f"-> Verifying {username} with Tracker...")
    verify_resp = send_http_packet(TRACKER_IP, TRACKER_PORT, "POST", "/login", body, host_header=TRACKER_HOST)

    if verify_resp and (verify_resp.status_code == 302 or verify_resp.status_code == 200): 
        global MY_NAME, MY_SESSION_ID
        MY_NAME = username
        
        if verify_resp.headers and 'Set-Cookie' in verify_resp.headers:
            cookie_str = verify_resp.headers['Set-Cookie']
            cookies = []
            parts = cookie_str.split(';')
            for part in parts:
                part = part.strip()
                if part.startswith('sessionid=') or part.startswith('auth='):
                    cookies.append(part)
            
            if cookies:
                MY_SESSION_ID = "; ".join(cookies)
                print(f"-> Captured Cookies: {MY_SESSION_ID}")
        
        register_ip = MY_IP
        if register_ip == '0.0.0.0':
            register_ip = get_local_ip()

        print(f"-> Registering {MY_NAME} to Tracker...")
        register_body = f"username={MY_NAME}&port={MY_PORT}&ip={register_ip}"
        send_http_packet(TRACKER_IP, TRACKER_PORT, "POST", "/submit-info", register_body, host_header=TRACKER_HOST, cookie=MY_SESSION_ID)
        
        return True # Login success
    
    print(f"-> Login failed for {username} (Tracker denied)")
    return False # Login failed

@app.route('/chat', methods=['POST'])
def receive_p2p_message(headers, body):
    print(f"\n>>> [P2P RECEIVED] {body}")
    
    data = {}
    if body:
        for pair in body.split('&'):
            if '=' in pair: k, v = pair.split('=', 1); data[k] = v.replace('+', ' ')
            
    sender = data.get('from', 'Unknown')
    msg = data.get('msg', '')
    
    if msg:
        add_to_history(sender, sender, msg)
        
    return "OK"

@app.route('/get-list', methods=['GET'])
@app.route('/get-list/', methods=['GET'])
def api_get_list(headers, body):
    resp = send_http_packet(TRACKER_IP, TRACKER_PORT, "GET", "/get-list", host_header=TRACKER_HOST, cookie=MY_SESSION_ID)
    if resp:
        return resp.body # Return raw JSON from Tracker to Web Browser
    return "{}"

# --- E. API: SEND P2P MESSAGE (FOR WEB) ---
@app.route('/send-peer', methods=['POST'])
@app.route('/send-peer/', methods=['POST'])
def api_send_p2p(headers, body):
    """
    Web Browser sends Form here -> Python Peer sends to target Python Peer
    Body: target_ip=...&target_port=...&message=...
    """
    data = {}
    if body:
        for pair in body.split('&'):
            if '=' in pair: k, v = pair.split('=', 1); data[k] = v.replace('+', ' ')

    target_ip = data.get('target_ip')
    target_port = data.get('target_port')
    msg = data.get('message')

    if target_ip and target_port and msg:
        # 1. Find target Peer name to save to Channel
        target_name = f"{target_ip}:{target_port}" # Default fallback
        
        # Get list from tracker to map IP:Port -> Name
        try:
            resp = send_http_packet(TRACKER_IP, TRACKER_PORT, "GET", "/get-list", host_header=TRACKER_HOST, cookie=MY_SESSION_ID)
            if resp and resp.body:
                peers = json.loads(resp.body)
                for name, info in peers.items():
                    if str(info['ip']) == str(target_ip) and str(info['port']) == str(target_port):
                        target_name = info.get('username', name)
                        break
        except:
            pass

        # 2. Send P2P
        p2p_body = f"from={MY_NAME}&msg={msg}"
        send_http_packet(target_ip, target_port, "POST", "/chat", p2p_body)
        
        # 3. Save to my history (Channel is receiver's name)
        add_to_history(target_name, "Me", msg)
        
        return "Sent successfully! <a href='/chat.html'>Go back</a>"
    
    return "Missing information!"

# --- F. API: BROADCAST MESSAGE (FOR WEB) ---
@app.route('/broadcast-peer', methods=['POST'])
@app.route('/broadcast-peer/', methods=['POST'])
def api_broadcast(headers, body):
    """
    Send message to all peers in the network.
    """
    # 1. Parse body message
    data = {}
    if body:
        for pair in body.split('&'):
            if '=' in pair: k, v = pair.split('=', 1); data[k] = v.replace('+', ' ')
    
    msg = data.get('message')
    if not msg:
        return "Missing message content!"

    # 2. Get peer list from Tracker
    resp = send_http_packet(TRACKER_IP, TRACKER_PORT, "GET", "/get-list", host_header=TRACKER_HOST, cookie=MY_SESSION_ID)
    if not resp or not resp.body:
        return "Cannot get peer list from Tracker!"

    try:
        peers = json.loads(resp.body)
    except:
        return "Error parsing peer list!"

    # 3. Send to each peer
    count = 0
    p2p_body = f"from={MY_NAME}&msg={msg} (Broadcast)"
    
    for user, info in peers.items():
        # Skip sending to self
        if str(info['ip']) == str(MY_IP) and int(info['port']) == int(MY_PORT):
            continue
            
        # Send
        print(f"-> Broadcasting to {user} ({info['ip']}:{info['port']})")
        send_http_packet(info['ip'], info['port'], "POST", "/chat", p2p_body)
        
        # Save to history (Channel is receiver's name)
        add_to_history(user, "Me", f"{msg} (Broadcast)")
        
        count += 1

    return f"Broadcasted to {count} peers! <a href='/chat.html'>Go back</a>"

@app.route('/connect-peer', methods=['POST'])
@app.route('/connect-peer/', methods=['POST'])
def connect_peer(headers, body):
    return "OK"

@app.route('/get-channels', methods=['GET'])
@app.route('/get-channels/', methods=['GET'])
def api_get_channels(headers, body):
    return json.dumps(CHAT_HISTORY)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog='PeerNode', description='P2P Chat Node')
    parser.add_argument('--server-ip', default='0.0.0.0')
    parser.add_argument('--server-port', type=int, default=9000, help="Port to run this Peer")

    args = parser.parse_args()
    
    MY_IP = args.server_ip
    MY_PORT = args.server_port

    print(f"[Peer] Starting node at {MY_IP}:{MY_PORT}")
    print(f"[Peer] Target Tracker: {TRACKER_IP}:{TRACKER_PORT}")

    app.prepare_address(MY_IP, MY_PORT)
    app.run()