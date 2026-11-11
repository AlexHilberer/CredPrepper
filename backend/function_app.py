import azure.functions as functions

from config.wsgi import application
from exams.imports import dispatch

app = functions.WsgiFunctionApp(
    app=application,
    http_auth_level=functions.AuthLevel.ANONYMOUS,
)


@app.function_name("dispatch_import")
@app.queue_trigger(arg_name="message", queue_name="import-requests", connection="AzureWebJobsStorage")
def dispatch_import(message: functions.QueueMessage):
    dispatch.send(message.get_body().decode())
