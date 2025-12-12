import subprocess
import time
import sys
import os

def run_in_new_window(title, command):
    print(f"Launching {title}...")
    # Windows specific: start a new command prompt window
    # /k keeps the window open after the command finishes (or crashes)
    # We use shell=True to access the 'start' command
    full_command = f'start "{title}" cmd /k "{command}"'
    subprocess.run(full_command, shell=True)

if __name__ == "__main__":
    # 1. Start Proxy (Use Local Config)
    run_in_new_window("Proxy Server", "python start_proxy.py --config config/proxy_local.conf")
    time.sleep(2)

    # 2. Start Tracker A (Local Mode)
    run_in_new_window("Tracker A (8000)", "python start_sampleapp.py --server-port 8000 --local")
    time.sleep(1)

    # 3. Start Tracker B (Local Mode)
    run_in_new_window("Tracker B (9000)", "python start_sampleapp.py --server-port 9000 --local")
    time.sleep(1)

    # 4. Start Peer (Use port 9005 to avoid conflict with Tracker B on 9000)
    run_in_new_window("Peer Client", "python peer.py --server-port 9005")
    run_in_new_window("Peer Client", "python peer.py --server-port 9001")
    run_in_new_window("Peer Client", "python peer.py --server-port 9002")
    
    print("All services launched.")
