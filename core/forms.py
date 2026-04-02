from django import forms
from .models import User, Equipment
from .models import SiteSetting

class RulesForm(forms.ModelForm):
    class Meta:
        model = SiteSetting
        fields = ['rules_content']
        widgets = {
            'rules_content': forms.Textarea(attrs={'class': 'form-control', 'rows': 15}),
        }

class RegisterForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput)
    niigata_question = forms.CharField(
        label="NIIGATAで一番ハンサムなのは誰ですか？",
        required=False
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'role']

    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get("role")
        answer = cleaned_data.get("niigata_question")

        if role == 'admin' and (not answer or answer.upper() != "PHAP"):
            raise forms.ValidationError(
                "回答が正しくありません。管理者として登録することはできません。"
            )
        return cleaned_data


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ['name', 'serial', 'description', 'condition', 'status', 'image']
        labels = {
            'name': '備品名',
            'serial': '管理番号（重複不可）',
            'description': '機器の詳細説明',
            'condition': '現在の状態',
            'status': '在庫状況',
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'condition': forms.Textarea(attrs={'rows': 2}),
        }

class BorrowForm(forms.Form):
    reason = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': '使用目的を具体的に入力してください…'
        }),
        label="設備の貸出理由"
    )
    agreement = forms.BooleanField(
        required=True,
        label="利用規則を遵守し、設備を適切に管理することを誓約します。"
    )

class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone', 'student_id', 'classroom', 'profile_picture', 'cover_photo']
        labels = {
            'first_name': '名',
            'last_name': '姓',
            'email': 'メールアドレス',
            'phone': '電話番号 ',
            'student_id': '学籍番号',
            'classroom': 'クラス',
            'profile_picture': 'プロフィール画像',
            'cover_photo': '背景画像',
        }
        # Thêm class Bootstrap cho các ô nhập liệu
        widgets = {
            field: forms.TextInput(attrs={'class': 'form-control'}) 
            for field in ['first_name', 'last_name', 'phone', 'student_id', 'classroom']
        }