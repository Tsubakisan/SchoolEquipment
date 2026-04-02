from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.dispatch import receiver
from PIL import Image
import os

# =====================================================
# 1. Quản lý người dùng và Hồ sơ cá nhân
# =====================================================
class User(AbstractUser):
    ROLE_CHOICES = [
        ('admin', '管理者'),
        ('student', '学生'),
    ]
    role = models.CharField(
        max_length=10, 
        choices=ROLE_CHOICES, 
        default='student', 
        verbose_name='利用区分'
    )
    
    # --- Thông tin hồ sơ chi tiết ---
    phone = models.CharField(max_length=15, blank=True, null=True, verbose_name="電話番号")
    student_id = models.CharField(max_length=20, blank=True, null=True, verbose_name="学籍番号")
    classroom = models.CharField(max_length=50, blank=True, null=True, verbose_name="クラス")
    cover_photo = models.ImageField(upload_to='covers/', blank=True, null=True, verbose_name="背景画像")
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True, verbose_name="プロフィール画像")

    def __str__(self):
        return self.username

    def save(self, *args, **kwargs):
        # Tự động xóa ảnh cũ khi người dùng thay ảnh Profile hoặc Cover mới
        try:
            this = User.objects.get(id=self.id)
            if this.profile_picture and self.profile_picture != this.profile_picture:
                if os.path.isfile(this.profile_picture.path):
                    os.remove(this.profile_picture.path)
            if this.cover_photo and self.cover_photo != this.cover_photo:
                if os.path.isfile(this.cover_photo.path):
                    os.remove(this.cover_photo.path)
        except User.DoesNotExist:
            pass
        super().save(*args, **kwargs)


# =====================================================
# 2. Quản lý thông tin Thiết bị
# =====================================================
class Equipment(models.Model):
    STATUS_CHOICES = [
        ('available', '利用可能'),
        ('borrowed', '貸出中'),
        ('damaged', '故障中'),
    ]

    name = models.CharField(max_length=200, verbose_name='備品名')
    serial = models.CharField(max_length=50, unique=True, verbose_name='管理番号')
    description = models.TextField(verbose_name='機器の詳細説明')
    condition = models.TextField(verbose_name='現在の状態')
    status = models.CharField(
        max_length=20, 
        default='available', 
        choices=STATUS_CHOICES, 
        verbose_name='在庫状況'
    )
    image = models.ImageField(
        upload_to='equipment_pics/', 
        null=True, 
        blank=True, 
        verbose_name='画像'
    )

    def __str__(self):
        return f"{self.name} ({self.serial})"

    def save(self, *args, **kwargs):
        # 1. Xử lý xóa ảnh cũ khỏi ổ cứng khi Admin tải lên ảnh mới (Tránh nhân đôi file)
        try:
            this = Equipment.objects.get(id=self.id)
            if this.image and self.image != this.image:
                if os.path.isfile(this.image.path):
                    os.remove(this.image.path)
        except Equipment.DoesNotExist:
            pass

        # 2. Lưu thông tin vào Database
        super().save(*args, **kwargs)

        # 3. Tự động thu nhỏ ảnh nếu quá lớn (>800px) để tiết kiệm bộ nhớ
        if self.image:
            try:
                img = Image.open(self.image.path)
                if img.height > 800 or img.width > 800:
                    img.thumbnail((800, 800))
                    img.save(self.image.path)
            except Exception as e:
                print(f"Lỗi xử lý ảnh: {e}")


# =====================================================
# 3. Các Model liên quan đến Mượn/Trả/Thông báo/Quy định
# =====================================================

class BorrowRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', '承認待ち'), ('approved', '承認済み'),
        ('rejected', '却下'), ('returned', '返却済み'),
    ]
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, verbose_name='備品')
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name='申請者')
    date_requested = models.DateTimeField(auto_now_add=True, verbose_name='申請日')
    status = models.CharField(max_length=20, default='pending', choices=STATUS_CHOICES, verbose_name='申請状況')
    reason = models.TextField(null=True, blank=True, verbose_name='借用理由')

class SiteSetting(models.Model):
    title = models.CharField(max_length=100, default="利用案内・規則")
    rules_content = models.TextField(verbose_name="規定内容")
    updated_at = models.DateTimeField(auto_now=True)

class ContactMessage(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Người gửi")
    message = models.TextField(verbose_name="Nội dung")
    admin_reply = models.TextField(null=True, blank=True, verbose_name="Phản hồi của Admin")
    created_at = models.DateTimeField(auto_now_add=True)

class Reservation(models.Model):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, verbose_name="備品")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="予約者")
    reserved_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


# =====================================================
# 4. SIGNALS: Tự động xóa file vật lý khi xóa dữ liệu trong web
# =====================================================

@receiver(models.signals.post_delete, sender=Equipment)
def auto_delete_file_on_delete_equipment(sender, instance, **kwargs):
    """Xóa ảnh thiết bị khỏi thư mục media khi thiết bị bị xóa"""
    if instance.image:
        if os.path.isfile(instance.image.path):
            os.remove(instance.image.path)

@receiver(models.signals.post_delete, sender=User)
def auto_delete_file_on_delete_user(sender, instance, **kwargs):
    """Xóa ảnh đại diện và ảnh nền khi tài khoản bị xóa"""
    if instance.profile_picture:
        if os.path.isfile(instance.profile_picture.path):
            os.remove(instance.profile_picture.path)
    if instance.cover_photo:
        if os.path.isfile(instance.cover_photo.path):
            os.remove(instance.cover_photo.path)