import re

from django import forms

from .models import Order


class CartForm(forms.Form):
    quantity = forms.IntegerField(label='Количество', min_value=1, max_value=99, initial=1)


class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ('name', 'phone', 'address')

    def clean_phone(self):
        phone = self.cleaned_data['phone']
        digits = re.sub(r'\D', '', phone)
        if not re.fullmatch(r'\+?[0-9 ()-]+', phone) or not 10 <= len(digits) <= 15:
            raise forms.ValidationError('Введите телефон из 10–15 цифр. Можно использовать +, пробелы, скобки и дефисы.')
        return phone
