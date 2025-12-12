#
# Copyright (C) 2025 pdnguyen of HCMC University of Technology VNU-HCM.
# All rights reserved.
# This file is part of the CO3093/CO3094 course.
#
# WeApRous release
#
# The authors hereby grant to Licensee personal permission to use
# and modify the Licensed Source Code for the sole purpose of studying
# while attending the course
#

"""
daemon.httpadapter
~~~~~~~~~~~~~~~~~

This module provides a http adapter object to manage and persist 
http settings (headers, bodies). The adapter supports both
raw URL paths and RESTful route definitions, and integrates with
Request and Response objects to handle client-server communication.
"""

from .request import Request
from .response import Response
from .dictionary import CaseInsensitiveDict

from db.sessions import SESSION_STORE, generate_session_id

class HttpAdapter:
    """
    A mutable :class:`HTTP adapter <HTTP adapter>` for managing client connections
    and routing requests.

    The `HttpAdapter` class encapsulates the logic for receiving HTTP requests,
    dispatching them to appropriate route handlers, and constructing responses.
    It supports RESTful routing via hooks and integrates with :class:`Request <Request>` 
    and :class:`Response <Response>` objects for full request lifecycle management.

    Attributes:
        ip (str): IP address of the client.
        port (int): Port number of the client.
        conn (socket): Active socket connection.
        connaddr (tuple): Address of the connected client.
        routes (dict): Mapping of route paths to handler functions.
        request (Request): Request object for parsing incoming data.
        response (Response): Response object for building and sending replies.
    """

    __attrs__ = [
        "ip",
        "port",
        "conn",
        "connaddr",
        "routes",
        "request",
        "response",
    ]

    def __init__(self, ip, port, conn, connaddr, routes):
        """
        Initialize a new HttpAdapter instance.

        :param ip (str): IP address of the client.
        :param port (int): Port number of the client.
        :param conn (socket): Active socket connection.
        :param connaddr (tuple): Address of the connected client.
        :param routes (dict): Mapping of route paths to handler functions.
        """

        #: IP address.
        self.ip = ip
        #: Port.
        self.port = port
        #: Connection
        self.conn = conn
        #: Conndection address
        self.connaddr = connaddr
        #: Routes
        self.routes = routes
        #: Request
        self.request = Request()
        #: Response
        self.response = Response()

    def handle_client(self, conn, addr, routes):
        """
        Handle an incoming client connection.

        This method reads the request from the socket, prepares the request object,
        invokes the appropriate route handler if available, builds the response,
        and sends it back to the client.

        :param conn (socket): The client socket connection.
        :param addr (tuple): The client's address.
        :param routes (dict): The route mapping for dispatching requests.
        """

        # Connection handler.
        self.conn = conn        
        # Connection address.
        self.connaddr = addr
        # Request handler
        req = self.request
        # Response handler
        resp = self.response

        # Handle the request
        msg = conn.recv(1024).decode()
        req.prepare(msg, routes)

        is_secure_mode = ('POST', '/login') in routes

        public_paths = [
            '/login.html',  # Trang giao diện đăng nhập
            '/favicon.ico',
            '/chat',
            '/broadcast-peer',
            '/get-channels',
            '/send-peer',
            '/get-list', '/get-list/',
            '/submit-info', '/submit-info/',
            '/add-list', '/add-list/',
            '/connect-peer', '/connect-peer/',
            '/broadcast-peer/',
            '/send-peer/',
            '/get-channels/'
        ]
        
        is_public_request = (req.path and req.path in public_paths) or \
                            (req.path and req.path.startswith('/static/')) or \
                            (req.method == 'POST' and req.path == '/login')

        # Check for auth=true cookie
        auth_cookie = req.cookies.get('auth')
        is_auth_valid = (auth_cookie == 'true')

        if req.method == 'POST' and req.path == '/login':
            if req.hook:
                # Gọi hàm login_handler, hàm này trả về True/False
                login_success = req.hook(headers=req.headers, body=req.body)
                
                if login_success:
                    # Tạo Session mới
                    new_sess = generate_session_id()
                    SESSION_STORE[new_sess] = {"user": "authorized"}

                    # Build response thành công - redirect to index.html
                    # Set-Cookie: auth=true
                    resp.status_code = 302
                    resp.reason = "Found"
                    redirect_response = (
                        f"HTTP/1.1 302 Found\r\n"
                        f"Location: /index.html\r\n"
                        f"Set-Cookie: sessionid={new_sess}; Path=/; HttpOnly\r\n"
                        f"Set-Cookie: auth=true; Path=/; HttpOnly\r\n"
                        f"Content-Length: 0\r\n"
                        f"\r\n"
                    ).encode('utf-8')
                    
                    conn.sendall(redirect_response)
                    conn.close()
                    return
                else:
                    # Đăng nhập sai -> 401
                    conn.sendall(b"HTTP/1.1 401 Unauthorized\r\n\r\nLogin Failed")
                    conn.close()
                    return

        if is_secure_mode:
            if not is_public_request and not is_auth_valid:
                print(f"[Security] Blocked access to {req.path}. Auth Cookie: {auth_cookie}")

                # Simple check: if it looks like an API call (no extension), return JSON error
                if req.path and '.' not in req.path:
                    conn.sendall(b"HTTP/1.1 401 Unauthorized\r\nContent-Type: application/json\r\n\r\n{\"error\": \"Unauthorized\", \"message\": \"Please login first\"}")
                else:
                    conn.sendall(b"HTTP/1.1 401 Unauthorized\r\nContent-Type: text/html\r\n\r\n<h1>401 Access Denied</h1><p><a href='/login.html'>Go to Login</a></p>")
                
                conn.close()
                return
            # Nếu Session hợp lệ -> Cho qua (xuống phần build_response)
            
        else:
            # Guest mode logic (optional, but keeping it simple)
            pass


        if req.hook and req.path != '/login':
             hook_result = req.hook(headers=req.headers, body=req.body)
             
             if isinstance(hook_result, str):
                 # Hook returned content (HTML/JSON) -> Serve it directly
                resp.status_code = 200
                resp.reason = "OK"
                resp._content = hook_result.encode('utf-8')
                 
                 # Simple content-type detection
                if hook_result.strip().startswith('{') or hook_result.strip().startswith('['):
                     resp.headers['Content-Type'] = 'application/json'
                else:
                     resp.headers['Content-Type'] = 'text/html'
                     
                response = resp.build_response_header(req) + resp._content
                print(f"[Response] Served dynamic content for {req.path}")
                conn.sendall(response)
                conn.close()
                return

        # Build response (Static files)
        response = resp.build_response(req)

        print(f"{response}")
        conn.sendall(response)
        conn.close()

    @property
    def extract_cookies(self, req, resp):
        """
        Build cookies from the :class:`Request <Request>` headers.

        :param req:(Request) The :class:`Request <Request>` object.
        :param resp: (Response) The res:class:`Response <Response>` object.
        :rtype: cookies - A dictionary of cookie key-value pairs.
        """
        cookies = {}
        for header in headers:
            if header.startswith("Cookie:"):
                cookie_str = header.split(":", 1)[1].strip()
                for pair in cookie_str.split(";"):
                    key, value = pair.strip().split("=")
                    cookies[key] = value
        return cookies

    def build_response(self, req, resp):
        """Builds a :class:`Response <Response>` object 

        :param req: The :class:`Request <Request>` used to generate the response.
        :param resp: The  response object.
        :rtype: Response
        """
        response = Response()

        # Set encoding.
        response.encoding = get_encoding_from_headers(response.headers)
        response.raw = resp
        response.reason = response.raw.reason

        if isinstance(req.url, bytes):
            response.url = req.url.decode("utf-8")
        else:
            response.url = req.url

        # Add new cookies from the server.
        response.cookies = extract_cookies(req)

        # Give the Response some context.
        response.request = req
        response.connection = self

        return response

    def get_connection(self, url, proxies=None):
        """Returns a url connection for the given URL. 

        :param url: The URL to connect to.
        :param proxies: (optional) A Requests-style dictionary of proxies used on this request.
        :rtype: int
        """

        proxy = select_proxy(url, proxies)

        if proxy:
            proxy = prepend_scheme_if_needed(proxy, "http")
            proxy_url = parse_url(proxy)
            if not proxy_url.host:
                raise InvalidProxyURL(
                    "Please check proxy URL. It is malformed "
                    "and could be missing the host."
                )
            proxy_manager = self.proxy_manager_for(proxy)
            conn = proxy_manager.connection_from_url(url)
        else:
            # Only scheme should be lower case
            parsed = urlparse(url)
            url = parsed.geturl()
            conn = self.poolmanager.connection_from_url(url)

        return conn


    def add_headers(self, request):
        """
        Add headers to the request.

        This method is intended to be overridden by subclasses to inject
        custom headers. It does nothing by default.

        
        :param request: :class:`Request <Request>` to add headers to.
        """
        pass

    def build_proxy_headers(self, proxy):
        """Returns a dictionary of the headers to add to any request sent
        through a proxy. 

        :class:`HttpAdapter <HttpAdapter>`.

        :param proxy: The url of the proxy being used for this request.
        :rtype: dict
        """
        headers = {}
        #
        # TODO: build your authentication here
        #       username, password =...
        # we provide dummy auth here
        #
        username, password = ("user1", "password")

        if username:
            headers["Proxy-Authorization"] = (username, password)

        return headers