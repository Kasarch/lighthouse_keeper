from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import close_old_connections

from authentication.services.exchange import InvalidExchangeCodeError, consume_exchange_code, create_exchange_code
from users.models import User


@pytest.mark.django_db(transaction=True)
def test_only_one_concurrent_exchange_succeeds_on_postgresql() -> None:
    code = create_exchange_code(User.objects.create_user())
    barrier = Barrier(2)

    def exchange() -> bool:
        close_old_connections()
        barrier.wait()
        try:
            consume_exchange_code(code)
        except InvalidExchangeCodeError:
            return False
        finally:
            close_old_connections()
        return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: exchange(), range(2)))

    assert sorted(results) == [False, True]
