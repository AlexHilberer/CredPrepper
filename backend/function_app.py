import azure.functions as functions

from config.wsgi import application

app = functions.WsgiFunctionApp(
    app=application,
    http_auth_level=functions.AuthLevel.ANONYMOUS,
)
