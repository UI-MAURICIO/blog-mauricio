from django.contrib.admin.models import LogEntry


def recent_admin_activity(user, limit=6):
    activities = []
    entries = (
        LogEntry.objects.filter(user=user)
        .select_related("content_type")
        .order_by("-action_time")[:limit]
    )
    for entry in entries:
        model = entry.content_type.model_class() if entry.content_type else None
        can_modify = bool(
            model
            and not entry.is_deletion()
            and user.has_perm(
                f"{entry.content_type.app_label}.change_{entry.content_type.model}"
            )
        )
        activities.append(
            {
                "entrada": entry,
                "url": entry.get_admin_url() if can_modify else "",
                "tipo": (
                    "Creado"
                    if entry.is_addition()
                    else "Editado"
                    if entry.is_change()
                    else "Eliminado"
                    if entry.is_deletion()
                    else "Actividad"
                ),
            }
        )
    return activities
