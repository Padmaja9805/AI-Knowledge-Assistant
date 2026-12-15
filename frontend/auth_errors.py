def auth_error_message(status_code, payload, response_text=""):
    if status_code == 401:
        return "The email or password is incorrect. Please check both and try again."

    detail = payload.get("detail") if isinstance(payload, dict) else None
    if status_code == 422 and isinstance(detail, list):
        messages = []
        for error in detail:
            if not isinstance(error, dict):
                continue

            location = error.get("loc", [])
            field = location[-1] if location else None
            error_type = error.get("type")
            if field == "email":
                message = (
                    "Enter your email address."
                    if error_type == "missing"
                    else "Enter a valid email address."
                )
            elif field == "password":
                if error_type == "missing":
                    message = "Enter your password."
                elif error_type == "string_too_short":
                    message = "Password must be at least 10 characters."
                elif error_type == "string_too_long":
                    message = "Password must be 128 characters or fewer."
                else:
                    message = "Check your password and try again."
            else:
                continue

            if message not in messages:
                messages.append(message)

        if messages:
            return "\n".join(messages)
        return "Please check your email and password, then try again."

    if isinstance(detail, str):
        return detail
    if detail is not None:
        return str(detail)
    return response_text or f"Sign-in failed (HTTP {status_code})."
