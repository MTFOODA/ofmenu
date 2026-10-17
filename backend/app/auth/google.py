"""
Google OAuth / OpenID Connect verification for customer authentication.

This module verifies Google ID tokens received from the frontend and extracts
verified identity information. It does NOT trust any name/email values sent
directly from the frontend — all identity information comes from Google's
verified token.

Flow:
  React → POST /api/auth/google (ID token from Google Sign-In)
       → Flask verifies token with google-auth
       → Flask extracts verified google_id (sub), email, name
       → Flask finds or creates Customer
       → Flask creates application session via existing set_auth_session()
       → React continues with existing authenticated session

Security:
  - Token is verified against Google's public keys
  - Client ID (audience) is verified
  - Issuer (accounts.google.com / google.com) is verified
  - Expiration is verified
  - email_verified must be true
  - Only CUSTOMER role is assigned (server-side, hardcoded)
  - No Google secrets exposed to frontend
  - No tokens stored in localStorage
"""
import logging
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from flask import current_app

logger = logging.getLogger(__name__)

# Allowed Google token issuers (OpenID Connect)
_VALID_ISSUERS = ('accounts.google.com', 'https://accounts.google.com')

# Required fields in the verified token
_REQUIRED_FIELDS = ('sub', 'email', 'email_verified')


def verify_google_id_token(id_token_string):
    """
    Verify a Google ID token and return the verified claims.

    Args:
        id_token_string: The ID token string from Google Sign-In frontend flow.

    Returns:
        dict with verified claims: google_id, email, email_verified, name,
        given_name, family_name, picture

    Raises:
        ValueError: If the token is invalid, expired, wrong audience, or
                    email is not verified.
    """
    client_id = current_app.config.get('GOOGLE_CLIENT_ID')
    if not client_id:
        logger.error('GOOGLE_CLIENT_ID not configured')
        raise ValueError('Google authentication is not configured')

    try:
        # Verify the token with Google's public keys
        # This validates signature, expiration, issuer, and audience
        claims = id_token.verify_oauth2_token(
            id_token_string,
            google_requests.Request(),
            client_id,
        )

        # Verify the issuer
        issuer = claims.get('iss')
        if issuer not in _VALID_ISSUERS:
            logger.warning('Invalid Google token issuer: %s', issuer)
            raise ValueError('Invalid token issuer')

        # Verify email is verified by Google
        email_verified = claims.get('email_verified', False)
        if not email_verified:
            logger.warning('Unverified email from Google: %s', claims.get('email'))
            raise ValueError('Email not verified by Google')

        # Extract required fields
        google_id = claims.get('sub')
        email = claims.get('email')

        if not google_id or not email:
            raise ValueError('Token missing required fields')

        return {
            'google_id': google_id,
            'email': email.lower().strip(),
            'email_verified': email_verified,
            'name': claims.get('name', ''),
            'given_name': claims.get('given_name', ''),
            'family_name': claims.get('family_name', ''),
            'picture': claims.get('picture', ''),
        }

    except ValueError:
        # Re-raise ValueError from our checks
        raise
    except Exception as exc:
        # Catch any other verification errors (network, crypto, etc.)
        logger.warning('Google token verification failed: %s', type(exc).__name__)
        raise ValueError('Invalid Google authentication token')
