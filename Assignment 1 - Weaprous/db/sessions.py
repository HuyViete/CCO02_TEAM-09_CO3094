SESSION_STORE = {}
_session_counter = 0

def generate_session_id():
    """
    Generates a sequential session ID (1, 2, 3, 4, 5, ...) and stores it in SESSION_STORE.
    
    :return: The generated session ID as a string
    """
    global _session_counter
    _session_counter += 1
    session_id = str(_session_counter)
    SESSION_STORE[session_id] = {
        'id': session_id,
    }
    return session_id