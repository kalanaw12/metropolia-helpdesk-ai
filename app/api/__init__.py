from flask_smorest import Api as _Api


class Api(_Api):
    """flask-smorest Api that leaves error handling to the app.

    By default it turns every HTTP error in the whole app into JSON; here only
    /api/ paths get JSON errors (see app/security.py), web pages keep HTML.
    """

    def _register_error_handlers(self):
        pass


api = Api()
