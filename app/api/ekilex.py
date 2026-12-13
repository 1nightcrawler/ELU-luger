import json
import os
import urllib.error

from flask import current_app, jsonify, request

from . import api
from ..ekilex import cache_key, get_cache, lookup_word


@api.get("/word-lookup")
def get_word_lookup():
    word = request.args.get("word", "").strip()
    if not word:
        return jsonify({"error": "A word is required."}), 400

    cache = get_cache()
    key = cache_key(word)
    results = cache.get(key)

    if results is None:
        api_key = os.getenv("EKILEX_API_KEY")
        if not api_key:
            return jsonify({"error": "Word lookup is not configured."}), 503

        try:
            results = lookup_word(word, api_key)
        except (urllib.error.URLError, json.JSONDecodeError, UnicodeDecodeError):
            current_app.logger.exception("Ekilex word lookup failed")
            return jsonify({"error": "Word lookup is temporarily unavailable."}), 502
        cache[key] = results  # remember until the app restarts

    results = [
        {**result, "definitions": result["definitions"][:3]} for result in results
    ]
    return jsonify({"results": results})
