"""Bad Django migration with multiple issues"""

from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('myapp', '0001_initial'),
    ]

    operations = [
        # ML001: Destructive operations
        migrations.DeleteModel(
            name='OldSession',
        ),
        migrations.RemoveField(
            model_name='user',
            name='legacy_id',
        ),
        
        # ML003: ALTER operations
        migrations.AddField(
            model_name='product',
            name='description',
            field=models.TextField(default=''),
        ),
        migrations.AlterField(
            model_name='order',
            name='status',
            field=models.CharField(max_length=50),
        ),
        
        # ML005: Rename operations
        migrations.RenameModel(
            old_name='Customer',
            new_name='Client',
        ),
        migrations.RenameField(
            model_name='user',
            old_name='name',
            new_name='full_name',
        ),
        
        # ML006: Type change via AlterField
        migrations.AlterField(
            model_name='payment',
            name='amount',
            field=models.IntegerField(),
        ),
        
        # ML009: Raw SQL
        migrations.RunSQL(
            "UPDATE users SET status = 'active' WHERE last_login > NOW() - INTERVAL '30 days'",
        ),
        migrations.RunSQL(
            "DELETE FROM old_logs WHERE created_at < NOW() - INTERVAL '90 days'",
        ),
    ]
