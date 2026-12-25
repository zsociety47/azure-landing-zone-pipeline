"""Timer function: check each target every 5 minutes and log one line each."""
import json
import logging
import os

import azure.functions as func

from check import check_targets, load_targets

app = func.FunctionApp()


@app.timer_trigger(schedule="0 */5 * * * *", arg_name="timer", run_on_startup=False)
def uptime_check(timer: func.TimerRequest) -> None:
    targets = load_targets(os.environ.get("UPTIME_TARGETS", ""))
    for result in check_targets(targets):
        logging.info("UPTIME_CHECK %s", json.dumps(result, separators=(",", ":")))
