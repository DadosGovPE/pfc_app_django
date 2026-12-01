from django import forms
from django.db.models import Q
from .models import (
    Avaliacao,
    Curso,
    Subtema,
    User,
    PriorizacaoResposta,
)  # Certifique-se de importar o modelo Avaliacao
from django.forms import FileInput


CHOICES = [
    ("1", "1"),
    ("2", "2"),
    ("3", "3"),
    ("4", "4"),
    ("5", "5"),
    ("0", "N/A"),
]


class CursoAtaChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, curso):
        return f"{curso.data_inicio.year} - {curso.nome_formatado}"


class GerarAtaForm(forms.Form):
    SEM_NOMES = "sem_nomes"
    COM_NOMES = "com_nomes"
    APROVADAS = "aprovadas"
    TODAS = "todas"

    curso = CursoAtaChoiceField(
        label="Curso",
        queryset=Curso.objects.select_related("turma").order_by("-data_inicio", "-pk"),
        empty_label="Selecione o curso",
    )
    modo = forms.ChoiceField(
        label="Preenchimento da ata",
        choices=[(SEM_NOMES, "Sem nomes"), (COM_NOMES, "Com nomes dos inscritos")],
        initial=SEM_NOMES,
        widget=forms.RadioSelect,
    )
    inscricoes = forms.ChoiceField(
        label="Quais inscrições incluir?",
        choices=[
            (APROVADAS, "Somente inscrições aprovadas"),
            (TODAS, "Todas as inscrições"),
        ],
        initial=APROVADAS,
        required=False,
    )
    paginas = forms.IntegerField(
        label="Quantidade de páginas",
        min_value=1,
        max_value=100,
        initial=1,
        required=False,
    )

    def clean(self):
        dados = super().clean()
        campos_por_modo = {self.SEM_NOMES: "paginas", self.COM_NOMES: "inscricoes"}
        campo = campos_por_modo.get(dados.get("modo"))
        if campo and campo in dados and not dados[campo]:
            self.add_error(campo, self.fields[campo].error_messages["required"])
        return dados


class TrilhaAtivaForm(forms.ModelForm):
    """Oferece trilhas ativas, preservando o vínculo de registros antigos."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields.get("trilha")
        if campo is None:
            return

        permitidas = Q(ativa=True)
        if not self.instance._state.adding and self.instance.trilha_id:
            permitidas |= Q(pk=self.instance.trilha_id)
        campo.queryset = campo.queryset.filter(permitidas)


class AvaliacaoForm(forms.ModelForm):
    class Meta:
        model = Avaliacao
        fields = "__all__"  # Use todos os campos do modelo Avaliacao
        # widgets = {
        #     'nota_atributo1': forms.RadioSelect(),
        #     'nota_atributo2': forms.RadioSelect(),
        #     'nota_atributo3': forms.RadioSelect(),
        #     'nota_atributo4': forms.RadioSelect(),
        #     'nota_atributo5': forms.RadioSelect()
        # }
        # choices=CHOICES
        exclude = ["curso", "participante"]

    def __init__(self, *args, **kwargs):
        super(AvaliacaoForm, self).__init__(*args, **kwargs)

        # Personalize os widgets para usar classes do Bootstrap
        # for field_name, field in self.fields.items():
        #   field.widget.attrs['class'] = 'form-control'


class DateFilterForm(forms.Form):
    data_inicio = forms.DateField(
        label="Data de Início",
        required=False,
        widget=forms.TextInput(attrs={"type": "date"}),
    )
    data_fim = forms.DateField(
        label="Data de Fim",
        required=False,
        widget=forms.TextInput(attrs={"type": "date"}),
    )


class SubtemaForm(forms.ModelForm):
    class Meta:
        model = Subtema
        fields = [
            "nome",
            "tema",
            "cor",
        ]  # Inclui apenas o campo que você deseja modificar
        widgets = {
            "cor": forms.TextInput(attrs={"type": "color"}),
        }


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "telefone", "avatar"]
        widgets = {
            "avatar": forms.ClearableFileInput(attrs={"class": "form-control-file"})
        }

    telefone = forms.CharField(required=False, max_length=40, label="Telefone")


class UsuarioForm(forms.ModelForm):
    class Meta:
        model = User
        fields = "__all__"
        widgets = {
            "lotacao_fk": forms.Select(attrs={"class": "custom-select"}),
            "lotacao_especifica_fk": forms.Select(attrs={"class": "custom-select"}),
        }


class PriorizacaoRespostaForm(forms.ModelForm):
    class Meta:
        model = PriorizacaoResposta
        fields = ["comentario"]
        widgets = {
            "comentario": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Digite aqui. Caso haja mais de um curso, separe por ponto e vírgula.",
                }
            )
        }
        labels = {"comentario": "Sentiu falta de algum curso? Então diz pra gente:"}
