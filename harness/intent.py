"""Build intent: a request to make software goes to the Build add-on, not a chamber. Media prompts stay with the chambers."""
import re
BUILD = re.compile(r"\b(build|make|create|code|develop|program|write)\b(?:\W+\w+){0,6}?\W+(apps?|games?|websites?|web ?site|site|web ?page|landing page|tool|calculator|to-?do list|dashboard|extension|bot|program)\b", re.I)
MEDIA = re.compile(r"\b(video|clip|song|songs|music|lyrics?|track|beat|verse|chorus|trailer|animation|prompt)\b", re.I)
def build_intent(msg):
    return bool(BUILD.search(msg)) and not MEDIA.search(msg)
