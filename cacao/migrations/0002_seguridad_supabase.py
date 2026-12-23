"""En Supabase, todas las tablas del esquema «public» quedan expuestas por su API REST con la clave pública (anon).
Esta app no usa esa API: Django es el único que accede a la base de datos. Activar RLS (sin políticas) en todas
las tablas bloquea cualquier acceso desde la API pública. Django se conecta con el rol «postgres», que ignora RLS."""
from django.db import migrations


def activar_rls(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as c:
        c.execute("select tablename from pg_tables where schemaname = current_schema()")
        for (tabla,) in c.fetchall():
            c.execute(f'alter table "{tabla}" enable row level security')


class Migration(migrations.Migration):
    dependencies = [
        ('cacao', '0001_initial'),
        ('auth', '0012_alter_user_first_name_max_length'),
        ('contenttypes', '0002_remove_content_type_name'),
        ('sessions', '0001_initial'),
        ('admin', '0003_logentry_add_action_flag_choices'),
    ]
    operations = [migrations.RunPython(activar_rls, migrations.RunPython.noop)]
