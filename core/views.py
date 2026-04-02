# core/views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import User, Equipment, BorrowRequest, SiteSetting, ContactMessage, Reservation, Notification
from .forms import EquipmentForm, BorrowForm, RulesForm, UserProfileForm

# =====================================================
# 1. TRANG TĨNH & QUY ĐỊNH (STATIC & RULES)
# =====================================================

def home_view(request):
    """Trang chủ giới thiệu chung"""
    return render(request, 'home.html')

def contact_view(request):
    """Trang thông tin liên hệ"""
    return render(request, 'contact.html')

def rules_view(request):
    """Hiển thị quy định lấy từ Database"""
    setting, created = SiteSetting.objects.get_or_create(id=1)
    return render(request, 'rules.html', {'setting': setting})

@login_required
def update_rules(request):
    """Admin cập nhật nội dung quy định trực tiếp"""
    if request.user.role != 'admin':
        messages.error(request, "権限がありません。")
        return redirect('dashboard')
    
    setting, created = SiteSetting.objects.get_or_create(id=1)
    if request.method == 'POST':
        form = RulesForm(request.POST, instance=setting)
        if form.is_valid():
            form.save()
            messages.success(request, "利用規則を更新しました。")
            return redirect('rules')
    else:
        form = RulesForm(instance=setting)
    
    return render(request, 'form.html', {
        'form': form, 
        'title': '利用案内・規則の編集'
    })


# =====================================================
# 2. ĐĂNG KÝ TÀI KHOẢN 2 BƯỚC (REGISTRATION)
# =====================================================

def register_view(request):
    """Bước 1: Nhập thông tin cơ bản"""
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        role = request.POST.get('role')

        if User.objects.filter(username=username).exists():
            messages.error(request, "このユーザー名は既に使用されています。")
            return render(request, 'register.html')

        request.session['reg_data'] = {
            'username': username, 'email': email, 'password': password, 'role': role
        }

        if role == 'admin':
            return redirect('security_question')
        else:
            user = User.objects.create_user(username=username, email=email, password=password, role='student')
            login(request, user)
            messages.success(request, f"ようこそ {username} さん！登録が完了しました。")
            return redirect('dashboard')
    return render(request, 'register.html')

def security_question_view(request):
    """Bước 2: Câu hỏi bảo mật cho Quản trị viên"""
    reg_data = request.session.get('reg_data')
    if not reg_data:
        return redirect('register')

    if request.method == 'POST':
        answer = request.POST.get('answer', '').strip().upper()
        if answer == "PHAP":
            user = User.objects.create_user(
                username=reg_data['username'], email=reg_data['email'], 
                password=reg_data['password'], role='admin'
            )
            login(request, user)
            del request.session['reg_data']
            messages.success(request, "管理者として登録されました。")
            return redirect('dashboard')
        else:
            messages.error(request, "回答が正しくありません。登録できません。")
    return render(request, 'security_question.html')


# =====================================================
# 3. BẢNG ĐIỀU KHIỂN CHÍNH (DASHBOARD)
# =====================================================

@login_required
def dashboard(request):
    """Phân luồng giao diện Admin và Học sinh"""
    if request.user.role == 'admin':
        items = Equipment.objects.all().order_by('name')
        # Lấy các đơn chưa hoàn thành (Chờ duyệt + Đang mượn)
        requests = BorrowRequest.objects.exclude(status__in=['returned', 'rejected']).order_by('-date_requested')
        # Đếm số đơn chờ duyệt để hiện thông báo cho Admin
        pending_count = BorrowRequest.objects.filter(status='pending').count()
        
        return render(request, 'admin_dash.html', {
            'items': items, 
            'requests': requests,
            'pending_count': pending_count
        })
    else:
        search_query = request.GET.get('search', '')
        items = Equipment.objects.filter(name__icontains=search_query) if search_query else Equipment.objects.all()
        return render(request, 'student_dash.html', {'items': items})


# =====================================================
# 4. QUẢN LÝ THIẾT BỊ - CRUD (ADMIN ONLY)
# =====================================================

@login_required
def add_equipment(request):
    if request.user.role != 'admin': return redirect('dashboard')
    
    if request.method == 'POST':
        form = EquipmentForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "新しい備品を登録しました。")
            return redirect('dashboard')
    else:
        form = EquipmentForm()
    return render(request, 'form.html', {'form': form, 'title': '備品を登録'})

@login_required
def update_equipment(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.user.role != 'admin': return redirect('dashboard')

    if request.method == 'POST':
        form = EquipmentForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f"{item.name} の情報を更新しました。")
            return redirect('dashboard')
    else:
        form = EquipmentForm(instance=item)
    return render(request, 'form.html', {'form': form, 'title': '備品情報を更新'})

@login_required
def delete_equipment(request, pk):
    if request.user.role == 'admin':
        item = get_object_or_404(Equipment, pk=pk)
        name = item.name
        item.delete()
        messages.warning(request, f"{name} を削除しました。")
    return redirect('dashboard')


# =====================================================
# 5. QUY TRÌNH MƯỢN - DUYỆT - TRẢ (BORROW FLOW)
# =====================================================

@login_required
def borrow_item(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    if equipment.status != 'available':
        messages.error(request, "この備品は現在利用できません。")
        return redirect('dashboard')

    if request.method == 'POST':
        form = BorrowForm(request.POST)
        if form.is_valid():
            BorrowRequest.objects.create(
                equipment=equipment, student=request.user,
                reason=form.cleaned_data['reason'], status='pending'
            )
            # Khóa máy tạm thời để chờ duyệt
            equipment.status = 'borrowed'
            equipment.save()
            messages.success(request, "借用申請を送信しました。管理者の承認をお待ちください。")
            return redirect('borrow_history')
    else:
        form = BorrowForm()
    return render(request, 'borrow_confirm.html', {'form': form, 'equipment': equipment})

@login_required
def approve_request(request, pk):
    if request.user.role == 'admin':
        req = get_object_or_404(BorrowRequest, pk=pk)
        req.status = 'approved'
        req.save()
        messages.success(request, f"{req.student.username} さんの申請を承認しました。")
    return redirect('dashboard')

@login_required
def reject_request(request, pk):
    if request.user.role == 'admin':
        req = get_object_or_404(BorrowRequest, pk=pk)
        req.status = 'rejected'
        req.save()
        # Trả lại trạng thái sẵn sàng
        req.equipment.status = 'available'
        req.equipment.save()
        messages.error(request, f"{req.student.username} さんの申請を却下しました。")
    return redirect('dashboard')

@login_required
def return_item(request, pk):
    if request.user.role == 'admin':
        borrow_req = get_object_or_404(BorrowRequest, pk=pk)
        borrow_req.status = 'returned'
        borrow_req.save()
        # Đưa máy về trạng thái Sẵn sàng
        borrow_req.equipment.status = 'available'
        borrow_req.equipment.save()
        messages.success(request, f"{borrow_req.equipment.name} の返却を確認しました。")
    return redirect('dashboard')

@login_required
def borrow_history(request):
    if request.user.role == 'admin':
        history = BorrowRequest.objects.all().order_by('-date_requested')
    else:
        history = BorrowRequest.objects.filter(student=request.user).order_by('-date_requested')
    return render(request, 'history.html', {'history': history})

@login_required
def contact_view(request):
    if request.method == 'POST':
        message_text = request.POST.get('message')
        if message_text:
            ContactMessage.objects.create(user=request.user, message=message_text)
            messages.success(request, "お問い合わせを送信しました。")
            return redirect('contact')

    # Lấy tất cả bình luận, mới nhất hiện lên đầu
    all_messages = ContactMessage.objects.all().order_by('-created_at')
    return render(request, 'contact.html', {'all_messages': all_messages})

@login_required
def reply_contact(request, pk):
    if request.user.role != 'admin':
        return redirect('contact')
    
    msg = get_object_or_404(ContactMessage, pk=pk)
    if request.method == 'POST':
        reply_text = request.POST.get('admin_reply')
        msg.admin_reply = reply_text
        msg.save()
        messages.success(request, "返信を保存しました。")
    return redirect('contact')

@login_required
def delete_contact(request, pk):
    if request.user.role == 'admin':
        msg = get_object_or_404(ContactMessage, pk=pk)
        msg.delete()
        messages.error(request, "メッセージを削除しました。")
    return redirect('contact')

# 1. Thêm hàm đặt lịch cho học sinh
@login_required
def reserve_item(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    # Kiểm tra xem đã đặt chưa để tránh trùng lặp
    exists = Reservation.objects.filter(equipment=equipment, student=request.user, is_active=True).exists()
    
    if not exists:
        Reservation.objects.create(equipment=equipment, student=request.user)
        messages.success(request, f"{equipment.name}の予約が完了しました。返却時に通知されます。")
    else:
        messages.warning(request, "この備品は既に予約済みです。")
        
    return redirect('dashboard')

# 2. Sửa lại hàm trả đồ của Admin để gửi thông báo tự động
@login_required
def return_item(request, pk):
    if request.user.role != 'admin':
        return redirect('dashboard')
        
    borrow_req = get_object_or_404(BorrowRequest, pk=pk)
    equipment = borrow_req.equipment
    
    # Đổi trạng thái đơn mượn và thiết bị
    borrow_req.status = 'returned'
    borrow_req.save()
    equipment.status = 'available'
    equipment.save()

    # --- LOGIC THÔNG BÁO ---
    # Tìm người đặt lịch sớm nhất cho thiết bị này
    next_reservation = Reservation.objects.filter(equipment=equipment, is_active=True).order_by('reserved_at').first()
    
    if next_reservation:
        # Gửi thông báo cho người đó
        Notification.objects.create(
            user=next_reservation.student,
            message=f"予約していた備品「{equipment.name}」が返却されました。今すぐ貸出申請が可能です！"
        )
        # Đánh dấu lịch đặt này đã được xử lý
        next_reservation.is_active = False
        next_reservation.save()
        messages.info(request, f"予約者の {next_reservation.student.username} さんに通知を送りました。")
    
    return redirect('dashboard')

# 1. Trang hồ sơ cá nhân của người đang đăng nhập
@login_required
def profile_view(request):
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "プロフィールを更新しました。")
            return redirect('profile')
    else:
        form = UserProfileForm(instance=request.user)
    return render(request, 'profile.html', {'form': form, 'profile_user': request.user})

# 2. Trang chi tiết người dùng (Dành cho Admin xem thông tin học sinh)
@login_required
def user_detail_view(request, pk):
    if request.user.role != 'admin':
        return redirect('dashboard')
    target_user = get_object_or_404(User, pk=pk)
    # Lấy lịch sử mượn đồ của người này
    user_history = BorrowRequest.objects.filter(student=target_user).order_by('-date_requested')
    return render(request, 'profile.html', {
        'profile_user': target_user, 
        'user_history': user_history,
        'is_admin_view': True
    })