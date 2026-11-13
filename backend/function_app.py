import azure.functions as functions
from django.conf import settings

from config.wsgi import application
from exams.imports import dispatch

app = functions.WsgiFunctionApp(
    app=application,
    http_auth_level=functions.AuthLevel.ANONYMOUS,
)


def hand_over(message):
    dispatch.send(message.get_body().decode())


@app.function_name("dispatch_import_jobs")
@app.queue_trigger(arg_name="message", queue_name="import-jobs", connection="AzureWebJobsStorage")
def dispatch_import_jobs(message: functions.QueueMessage):
    hand_over(message)


@app.function_name("dispatch_import_commit")
@app.queue_trigger(arg_name="message", queue_name="import-commit", connection="AzureWebJobsStorage")
def dispatch_import_commit(message: functions.QueueMessage):
    hand_over(message)


@app.function_name("dispatch_import_embed")
@app.queue_trigger(arg_name="message", queue_name="import-embed", connection="AzureWebJobsStorage")
def dispatch_import_embed(message: functions.QueueMessage):
    hand_over(message)


@app.function_name("dispatch_verify")
@app.queue_trigger(arg_name="message", queue_name="verify-requests", connection="AzureWebJobsStorage")
def dispatch_verify(message: functions.QueueMessage):
    dispatch.send(message.get_body().decode(), settings.VERIFY_AGENT_URL)
