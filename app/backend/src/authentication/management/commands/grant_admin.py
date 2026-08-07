from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from authentication.models import OAuthAccount


class Command(BaseCommand):
    help = 'Grant Django Admin access to an existing Yandex OAuth account.'

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument('yandex_id')

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        yandex_id = str(options['yandex_id'])
        try:
            account = (
                OAuthAccount.objects.select_for_update()
                .select_related('user')
                .get(
                    provider=OAuthAccount.Provider.YANDEX,
                    provider_user_id=yandex_id,
                )
            )
        except OAuthAccount.DoesNotExist as exc:
            raise CommandError('Yandex OAuth account was not found.') from exc
        user = account.user
        fields_to_update: list[str] = []
        for field in ('is_staff', 'is_superuser', 'is_active'):
            if not getattr(user, field):
                setattr(user, field, True)
                fields_to_update.append(field)
        if fields_to_update:
            fields_to_update.append('updated_at')
            user.save(update_fields=fields_to_update)
        self.stdout.write(self.style.SUCCESS('Administrator access granted.'))
