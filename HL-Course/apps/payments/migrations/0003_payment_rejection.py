from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("payments", "0002_alter_payment_options_payment_payment_proof_and_more")]
    operations = [
        migrations.AddField(model_name="payment", name="rejection_reason", field=models.TextField(blank=True, default="", verbose_name="lý do từ chối")),
        migrations.AddField(model_name="payment", name="rejected_at", field=models.DateTimeField(blank=True, null=True, verbose_name="ngày từ chối")),
        migrations.AlterField(model_name="payment", name="status", field=models.CharField(choices=[("pending", "Chờ thanh toán"), ("paid", "Đã thanh toán"), ("cancelled", "Đã hủy"), ("rejected", "Bị từ chối")], default="pending", max_length=20, verbose_name="trạng thái")),
    ]
