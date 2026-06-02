"""Dependency factories used by FastAPI routes.

The actual factories live in :mod:`app.factories` so the backend can build the
KOA pipeline without depending on the ``project.api`` layer. This module just
re-exports them for the existing route imports.
"""

from koa.factories import *  # noqa: F401, F403
