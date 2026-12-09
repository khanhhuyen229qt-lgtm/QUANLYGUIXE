from django.db import migrations


ROLE_GROUPS = ("Admin", "NhanVien", "KhachHang")


def create_role_groups(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for group_name in ROLE_GROUPS:
        Group.objects.get_or_create(name=group_name)


class Migration(migrations.Migration):
    initial = True

    dependencies = [("auth", "0001_initial")]

    operations = [migrations.RunPython(create_role_groups, migrations.RunPython.noop)]
