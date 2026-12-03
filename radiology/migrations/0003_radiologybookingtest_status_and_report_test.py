from django.db import migrations, models
import django.db.models.deletion


STATUS_CHOICES = [
    ("requested", "Requested"),
    ("scheduled", "Scheduled"),
    ("arrived", "Arrived"),
    ("in_progress", "In Progress"),
    ("images_completed", "Images Completed"),
    ("report_pending", "Report Pending"),
    ("reported", "Reported"),
    ("verified", "Verified"),
    ("cancelled", "Cancelled"),
]


def copy_booking_status_to_test_rows(apps, schema_editor):
    BookingTest = apps.get_model("radiology", "RadiologyBookingTest")
    for item in BookingTest.objects.select_related("booking").iterator():
        item.status = item.booking.status
        item.save(update_fields=["status"])


class Migration(migrations.Migration):

    dependencies = [
        ("radiology", "0002_radiologybookingtest"),
    ]

    operations = [
        migrations.AddField(
            model_name="radiologybookingtest",
            name="status",
            field=models.CharField(
                choices=STATUS_CHOICES,
                default="requested",
                max_length=30,
            ),
        ),
        migrations.AddField(
            model_name="radiologybookingtest",
            name="scan_started_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="radiologybookingtest",
            name="scan_completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="radiologyreport",
            name="booking_test",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reports",
                to="radiology.radiologybookingtest",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="radiologyreport",
            unique_together={("booking", "booking_test", "version")},
        ),
        migrations.RunPython(
            copy_booking_status_to_test_rows,
            migrations.RunPython.noop,
        ),
    ]
