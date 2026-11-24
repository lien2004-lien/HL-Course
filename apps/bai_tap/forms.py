from django import forms

from .models import BaiTap
from .models import BaiNop

class BaiTapForm(forms.ModelForm):

    class Meta:
        model = BaiTap
        fields = [
            "tieu_de",
            "mo_ta",
            "tep_dinh_kem",
            "han_nop",
        ]

        widgets = {
            "tieu_de": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nhập tiêu đề bài tập",
            }),

            "mo_ta": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 5,
                "placeholder": "Nhập nội dung yêu cầu bài tập",
            }),

            "tep_dinh_kem": forms.ClearableFileInput(attrs={
                "class": "form-control",
            }),

            "han_nop": forms.DateTimeInput(attrs={
                "class": "form-control",
                "type": "datetime-local",
            }),
        }

    def clean_han_nop(self):
        han_nop = self.cleaned_data["han_nop"]

        from django.utils import timezone

        if han_nop <= timezone.now():
            raise forms.ValidationError(
                "Hạn nộp phải là thời điểm trong tương lai."
            )

        return han_nop

    




class BaiNopForm(forms.ModelForm):
    class Meta:
        model = BaiNop
        fields = ["tep_bai_lam", "ghi_chu"]
        widgets = {
            "ghi_chu": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Ghi chú cho giảng viên...",
            }),
        }
        labels = {
            "tep_bai_lam": "File bài làm",
            "ghi_chu": "Ghi chú",
        }    





class ChamBaiForm(forms.ModelForm):
    class Meta:
        model = BaiNop
        fields = ["diem", "nhan_xet"]
        labels = {
            "diem": "Điểm (thang 10)",
            "nhan_xet": "Nhận xét của giảng viên",
        }
        widgets = {
            "diem": forms.NumberInput(attrs={
                "min": "0",
                "max": "10",
                "step": "0.25",
                "placeholder": "Nhập điểm từ 0 đến 10",
            }),
            "nhan_xet": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Nhập nhận xét cho học viên...",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["diem"].required = True

    def clean_diem(self):
        diem = self.cleaned_data.get("diem")

        if diem is None or diem < 0 or diem > 10:
            raise forms.ValidationError(
                "Điểm phải nằm trong khoảng từ 0 đến 10."
            )

        return diem
