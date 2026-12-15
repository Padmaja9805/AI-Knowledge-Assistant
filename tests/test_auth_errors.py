import unittest

from frontend.auth_errors import auth_error_message


class AuthErrorMessageTests(unittest.TestCase):
    def test_validation_errors_explain_invalid_email_and_short_password(self):
        message = auth_error_message(
            422,
            {
                "detail": [
                    {
                        "loc": ["body", "email"],
                        "type": "value_error",
                    },
                    {
                        "loc": ["body", "password"],
                        "type": "string_too_short",
                    },
                ],
            },
        )

        self.assertIn("Enter a valid email address.", message)
        self.assertIn("Password must be at least 10 characters.", message)

    def test_wrong_credentials_do_not_reveal_which_field_is_incorrect(self):
        message = auth_error_message(401, {"detail": "Unauthorized"})

        self.assertEqual(
            message,
            "The email or password is incorrect. Please check both and try again.",
        )

    def test_other_auth_errors_keep_the_backend_message(self):
        message = auth_error_message(
            409,
            {"detail": "An account with this email already exists."},
        )

        self.assertEqual(message, "An account with this email already exists.")


if __name__ == "__main__":
    unittest.main()
