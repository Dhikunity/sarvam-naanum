"""The reasons the app can give when it can't do something. The pages translate the code."""

_REASONS = {
    "silent": (422, "I didn't hear anything. Please try again."),
    "unreadable": (422, "I couldn't read that. Please photograph one page, flat and in good light."),
    "too_long": (413, "That's too long. Please keep it under 30 seconds, or 500 characters."),
    "language": (422, "Naanum doesn't support this language yet."),
    "no_voice": (422, "There is no computer voice for this language yet. Please record your own voice."),
    "daily_limit": (429, "Naanum has reached today's limit. You can still listen to stories."),
    "unavailable": (503, "Naanum can't do this right now. Please try again."),
    "gone": (404, "This story is no longer here."),
    "closed": (409, "This story can no longer be changed."),
    "changed": (409, "Something is missing or has changed. Please look at your story again."),
    "not_available": (404, "This person isn't free to talk right now."),
    "over": (409, "This talk has ended."),
}


class ApiError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
        self.status, self.message = _REASONS[code]

    def body(self) -> dict:
        # After these we may not have been able to check for danger, so help is always offered.
        return {"code": self.code, "message": self.message, "show_help": self.code in ("daily_limit", "unavailable", "language")}
