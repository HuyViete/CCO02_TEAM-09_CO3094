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
daemon.request
~~~~~~~~~~~~~~~~~

This module provides a Request object to manage and persist 
request settings (cookies, auth, proxies).
"""
from .dictionary import CaseInsensitiveDict

class Request():
    """The fully mutable "class" `Request <Request>` object,
    containing the exact bytes that will be sent to the server.

    Instances are generated from a "class" `Request <Request>` object, and
    should not be instantiated manually; doing so may produce undesirable
    effects.

    Usage::

      >>> import deamon.request
      >>> req = request.Request()
      ## Incoming message obtain aka. incoming_msg
      >>> r = req.prepare(incoming_msg)
      >>> r
      <Request>
    """
    __attrs__ = [
        "method",
        "url",
        "headers",
        "body",
        "reason",
        "cookies",
        "body",
        "routes",
        "hook",
    ]

    def __init__(self):
        #: HTTP verb to send to the server.
        self.method = None
        #: HTTP URL to send the request to.
        self.url = None
        #: dictionary of HTTP headers.
        self.headers = None
        if self.headers is None: self.headers = {}
        #: HTTP path
        self.path = None        
        # The cookies set used to create Cookie header
        self.cookies = None
        #: request body to send to the server.
        self.body = None
        #: Routes
        self.routes = {}
        #: Hook point for routed mapped-path
        self.hook = None

    def extract_request_line(self, request):
        try:
            lines = request.splitlines()
            first_line = lines[0]
            method, path, version = first_line.split()

            if path == '/':
                path = '/index.html'
        except Exception:
            return None, None, None

        return method, path, version
             
    def prepare_headers(self, request):
        """Prepares the given HTTP headers."""
        lines = request.split('\r\n')
        headers = {}
        for line in lines[1:]:
            if ': ' in line:
                key, val = line.split(': ', 1)
                headers[key.lower()] = val
        return headers

    def prepare(self, request, routes=None):
        """Prepares the entire request with the given parameters."""

        # Prepare the request line from the request header
        self.method, self.path, self.version = self.extract_request_line(request)
        print("[Request] {} path {} version {}".format(self.method, self.path, self.version))

        #
        # @bksysnet Preapring the webapp hook with WeApRous instance
        # The default behaviour with HTTP server is empty routed
        #
        # TODO manage the webapp hook in this mounting point
        #
        
        if not routes == {}:
            self.routes = routes
            self.hook = routes.get((self.method, self.path))
            #
            # self.hook manipulation goes here
            # ...
            #

        self.headers = self.prepare_headers(request)
        
        # Extract body from POST requests
        if self.method == 'POST':
            # Split by double CRLF to separate headers from body
            parts = request.split('\r\n\r\n', 1)
            if len(parts) > 1:
                self.body = parts[1]
            else:
                self.body = None
        else:
            self.body = None
        
        cookies = self.headers.get('cookie', '')
            #
            #  TODO: implement the cookie function here
            #        by parsing the header            #
        self.cookies = {}
        if cookies:
            items = cookies.split(';')
            for item in items:
                if '=' in item:
                    key, val = item.strip().split('=', 1)
                    self.cookies[key] = val

        self.session_id = self.cookies.get('sessionid', None)

        return

    def prepare_body(self, data, files, json=None):
        self.prepare_content_length(data)
        self.body = data
        #
        # TODO prepare the request authentication
        #
	# self.auth = ...
        return


    def prepare_content_length(self, body):
        self.headers["Content-Length"] = "0"
        #
        # TODO prepare the request authentication
        #
	# self.auth = ...
        return


    def prepare_auth(self, auth, url=""):
        #
        # TODO prepare the request authentication
        #
	# self.auth = ...
        return

    def to_bytes(self):
        """
        Converts the Request object to a raw HTTP request bytes.
        """
        # Default to HTTP/1.1 if not set
        version = self.version if hasattr(self, 'version') and self.version else "HTTP/1.1"
        
        # Request Line
        req_line = f"{self.method} {self.path} {version}\r\n"
        
        # Headers
        headers_str = ""
        if self.headers:
            for k, v in self.headers.items():
                headers_str += f"{k}: {v}\r\n"
        
        # Body
        body_str = ""
        if self.body:
            body_str = self.body
            # Ensure Content-Length is set if body exists
            if "Content-Length" not in self.headers and "content-length" not in self.headers:
                headers_str += f"Content-Length: {len(body_str)}\r\n"
        
        full_req = f"{req_line}{headers_str}\r\n{body_str}"
        return full_req.encode('utf-8')

    # def to_bytes(self):
        """
        Chuyển đổi Request Object thành bytes để gửi qua socket.
        (Ngược lại với hàm prepare)
        """
        # 1. Chuẩn bị Request Line: POST /chat HTTP/1.1
        # Mặc định version là HTTP/1.1
        path = self.path if self.path else "/"
        method = self.method if self.method else "GET"
        req_line = f"{method} {path} HTTP/1.1"

        # 2. Chuẩn bị Headers
        header_lines = []
        
        # Đảm bảo có các header bắt buộc nếu user quên set
        if 'User-Agent' not in self.headers:
            self.headers['User-Agent'] = 'WeApRous-Client'
        
        # Tính Content-Length nếu có Body
        if self.body:
            self.headers['Content-Length'] = str(len(self.body))
        
        for k, v in self.headers.items():
            header_lines.append(f"{k}: {v}")
        
        # 3. Ghép thành chuỗi HTTP chuẩn
        # Cấu trúc: Request-Line \r\n Headers \r\n\r\n Body
        http_string = req_line + "\r\n" + "\r\n".join(header_lines) + "\r\n\r\n"
        
        if self.body:
            http_string += self.body

        return http_string.encode('utf-8')
