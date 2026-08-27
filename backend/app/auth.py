"""
Session-based auth, deliberately simple: a signed Flask session cookie
(no separate token store, no JWT library needed) and two roles.

  - "admin"  -- an internal Jazz/agency seat. Sees every business, can
    generate and activate plans for any of them.
  - "client" -- a single business's own login. Scoped server-side to
    that one business_id on every route that touches campaign data --
    the scoping happens here and in repository queries, never trusted
    from anything the client sends, so a client can't just pass a
    different business_id and see someone else's campaigns.

This is the real shape a multi-tenant version needs, just without the
extra infrastructure (password reset flows, invite links, etc.) a
production rollout would eventually add.
"""

from functools import wraps
from flask import session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

from . import repository as repo


def hash_password(raw):
    return generate_password_hash(raw)


def verify_login(username, password):
    user = repo.get_user_by_username(username)
    if not user or not check_password_hash(user["password_hash"], password):
        return None
    return user


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return repo.get_user_by_id(user_id)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"error": "not authenticated"}), 401
        return fn(user, *args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"error": "not authenticated"}), 401
        if user["role"] != "admin":
            return jsonify({"error": "admin access required"}), 403
        return fn(user, *args, **kwargs)
    return wrapper


def public_user(user):
    """Never send password_hash to the client."""
    return {
        "username": user["username"],
        "role": user["role"],
        "business_id": user["business_id"],
        "display_name": user["display_name"],
    }
