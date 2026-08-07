from unittest.mock import patch

import pytest
from django.core import signing

from authentication.services.state import create_oauth_state, verify_oauth_state


def test_state_can_be_verified() -> None:
    state = create_oauth_state()
    verify_oauth_state(state)


def test_tampered_state_is_rejected() -> None:
    state = create_oauth_state()
    with pytest.raises(signing.BadSignature):
        verify_oauth_state(state + 'tampered')


def test_expired_state_is_rejected() -> None:
    with patch('django.core.signing.time.time', return_value=1000):
        state = create_oauth_state()
    with patch('django.core.signing.time.time', return_value=2000), pytest.raises(signing.SignatureExpired):
        verify_oauth_state(state)
