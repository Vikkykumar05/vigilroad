import threading
import zmq


class SenderController(threading.Thread):
    """Send a pickled message over ZMQ REQ/REP with bounded timeouts and clean socket teardown."""

    def __init__(self, ip, port, msg, timeout_ms=10000):
        threading.Thread.__init__(self)
        self.daemon = True
        self.ip = ip
        self.port = port
        self.msg = msg
        self.timeout_ms = timeout_ms

    def run(self):
        context = None
        socket = None
        try:
            context = zmq.Context()
            socket = context.socket(zmq.REQ)
            socket.setsockopt(zmq.LINGER, 0)
            socket.setsockopt(zmq.SNDTIMEO, min(self.timeout_ms, 5000))
            socket.setsockopt(zmq.RCVTIMEO, self.timeout_ms)
            socket.connect(f"tcp://{self.ip}:{self.port}")
            socket.send_pyobj(self.msg)
            socket.recv_pyobj()
        except Exception as exc:
            print(f"SenderController ({self.ip}:{self.port}): {exc}")
        finally:
            if socket is not None:
                try:
                    socket.close(linger=0)
                except Exception:
                    pass
            if context is not None:
                try:
                    context.term()
                except Exception:
                    pass
