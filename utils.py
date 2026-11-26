from datetime import datetime
from flask import jsonify

def error(message, status=400, details=None):
    body = {"success": False, "error": {"message": message}}
    if details is not None:
        body["error"]["details"] = details
    return jsonify(body), status

def parse_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except (ValueError, AttributeError):
        raise ValueError("Format tanggal harus ISO 8601, contoh 2026-11-25T10:30:00")

def paginate_query(query):
    try:
        page = max(int(__import__("flask").request.args.get("page", 1)), 1)
        per_page = min(max(int(__import__("flask").request.args.get("per_page", 10)), 1), 100)
    except ValueError:
        raise ValueError("page dan per_page harus berupa angka")
    result = query.paginate(page=page, per_page=per_page, error_out=False)
    return result, {
        "page": result.page, "per_page": result.per_page,
        "total": result.total, "pages": result.pages
    }
