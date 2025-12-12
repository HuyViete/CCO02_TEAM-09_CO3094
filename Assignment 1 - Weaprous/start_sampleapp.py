#
# Copyright (C) 2025 pdnguyen of HCMC University of Technology VNU-HCM.
# All rights reserved.
# This file is part of the CO3093/CO3094 course,
# and is released under the "MIT License Agreement". Please see the LICENSE
# file that should have been included as part of this package.
#
# WeApRous release
#
# The authors hereby grant to Licensee personal permission to use
# and modify the Licensed Source Code for the sole purpose of studying
# while attending the course
#


"""
start_sampleapp
~~~~~~~~~~~~~~~~~

This module provides a sample RESTful web application using the WeApRous framework.

It defines basic route handlers and launches a TCP-based backend server to serve
HTTP requests. The application includes a login endpoint and a greeting endpoint,
and can be configured via command-line arguments.
"""

import json
import socket
import argparse
import os
import threading

from daemon.weaprous import WeApRous

PORT = 8000  # Default port
DB_FILE = "db/peers.json"
DB_LOCK = threading.Lock()

KNOWN_TRACKERS = []

app = WeApRous()

# --- SYNC FUNCTION ---
def sync_to_peer(target_ip, target_port, body):
    """
    Sends the registration data to another tracker so they stay in sync.
    """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect((target_ip, int(target_port)))
        
        payload = body
        content_len = len(payload)
        request = (
            f"POST /add-list HTTP/1.1\r\n"
            f"Host: {target_ip}:{target_port}\r\n"
            f"Content-Type: application/x-www-form-urlencoded\r\n"
            f"Content-Length: {content_len}\r\n"
            f"\r\n"
            f"{payload}"
        )
        s.sendall(request.encode())
        s.close()
    except Exception as e:
        pass

def load_peers():
    if not os.path.exists(DB_FILE):
        return {}
    try:
        with open(DB_FILE, 'r') as f:
            return json.load(f)
    except:
        return {}

def save_peer(username, ip, port):
    with DB_LOCK:
        peers = load_peers()
        peers[ip] = {"username": username, "ip": ip, "port": port}
        # Ensure directory exists
        os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)
        with open(DB_FILE, 'w') as f:
            json.dump(peers, f)
        return peers

def get_all_peers():
    with DB_LOCK:
        return load_peers()

def reset_db():
    """Resets the peers database to an empty state."""
    with DB_LOCK:
        os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)
        with open(DB_FILE, 'w') as f:
            json.dump({}, f)
    print(f"[Server] Database {DB_FILE} has been reset.")

def parse_body(body_str):
    data = {}
    if not body_str: return data
    pairs = body_str.split('&')
    for pair in pairs:
        if '=' in pair:
            key, val = pair.split('=', 1)
            data[key] = val
    return data

@app.route('/login', methods=['POST'])
def login(headers="guest", body="anonymous"):
    """
    Handle user login via POST request.

    This route simulates a login process and prints the provided headers and body
    to the console.

    :param headers (str): The request headers or user identifier.
    :param body (str): The request body or login payload.
    """
    print("[SampleApp] Logging in {} to {}".format(headers, body))
    data = parse_body(body)
    
    # Validate credentials: username="admin" and password="password"
    if data.get('username') == 'admin' and data.get('password') == 'password':
        return True
    return False

@app.route('/hello', methods=['PUT'])
def hello(headers, body):
    """
    Handle greeting via PUT request.

    This route prints a greeting message to the console using the provided headers
    and body.

    :param headers (str): The request headers or user identifier.
    :param body (str): The request body or message payload.
    """
    print ("[SampleApp] ['PUT'] Hello in {} to {}").format(headers, body)

@app.route('/submit-info', methods=['POST'])
@app.route('/submit-info/', methods=['POST'])
def submit_info(headers, body):
    data = parse_body(body)
    username = data.get('username')
    port = data.get('port')
    ip = data.get('ip')

    if username and port:
        save_peer(username, ip, port)
        print(f"[Server] Registered {username} at {ip}:{port}")
        
        # Broadcast to other trackers
        for t_ip, t_port in KNOWN_TRACKERS:
            threading.Thread(target=sync_to_peer, args=(t_ip, t_port, body)).start()

        return "OK"
    return "OK"

@app.route('/add-list', methods=['POST'])
@app.route('/add-list/', methods=['POST'])
def add_list(headers, body):
    data = parse_body(body)
    username = data.get('username')
    port = data.get('port')
    ip = data.get('ip')

    if username and port:
        save_peer(username, ip, port)
        print(f"[Server] Synced {username} at {ip}:{port} from another tracker")
        return "OK"
    return "OK"

@app.route('/get-list', methods=['GET'])
@app.route('/get-list/', methods=['GET'])
def list_peers(headers, body):
    peers = get_all_peers()
    return json.dumps(peers)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog='Backend', description='', epilog='Beckend daemon')
    parser.add_argument('--server-ip', default='0.0.0.0')
    parser.add_argument('--server-port', type=int, default=PORT)
 
    args = parser.parse_args()
    ip = args.server_ip
    port = args.server_port

    KNOWN_TRACKERS = [
        ('192.168.56.210', 9002),
        ('192.168.56.220', 9002)
    ]

    # Reset DB on startup
    reset_db()

    app.prepare_address(ip, port)
    app.run()