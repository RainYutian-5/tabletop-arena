"""Optional HTTP/WebSocket API (FastAPI).

Human coaching needs long-lived connections: match state streams to clients
over WebSocket, directives arrive within phase time windows. REST covers
definition upload/validation, match creation, replay, and analytics.
"""
