from flask_login import current_user
from flask import render_template, flash, current_app
from functools import wraps


# This decorator checks whether the logged-in user's role is allowed
# to access a particular route before running the original function.

# The wrapper receives the same arguments as the original route,
# allowing this decorator to work with routes that have different parameters.

# Only users whose role is included in the allowed roles can continue.

def role_required(roles):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if current_user.is_authenticated and current_user.role in roles:
                pass
            else:
                flash('You do not have permission to access this function.', 'error')
                return render_template('access_denied.html')
            if callable(getattr(current_app, "ensure_sync", None)):
                return current_app.ensure_sync(func)(*args, **kwargs)
            return func(*args, **kwargs)

        return wrapper

    return decorator
