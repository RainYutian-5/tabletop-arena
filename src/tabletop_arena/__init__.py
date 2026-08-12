"""tabletop-arena: universal architecture for AI tabletop games.

Layers:
  definition   - declarative game definition (DSL) schema, loading, validation
  core         - deterministic engine: events, visibility projection, phase machine
  agents       - seat agent protocol, model providers, human coaching
  adjudicator  - LLM adjudicator for free-discretion games (e.g. Blood on the Clocktower)
  persistence  - event-sourced storage, replay
  analysis     - match analytics and model evaluation
  api          - optional HTTP/WebSocket server
"""

__version__ = "0.1.0"
