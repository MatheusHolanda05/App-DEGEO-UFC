# screens/professor_codigo_recuperacao.py
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.clock import Clock
import time
import logging
from services.api_client import api

# Configurar logging
logger = logging.getLogger('degeo_app')

class ProfessorCodigoRecuperacaoScreen(Screen):
    def __init__(self, **kwargs):
        super(ProfessorCodigoRecuperacaoScreen, self).__init__(**kwargs)
        self.name = "professor_codigo_recuperacao"
        self.email = ""
        self.codigo = ""
        self.tempo_expiracao = 0
    
    def on_enter(self, *args):
        """Método chamado quando a tela é exibida"""
        Clock.schedule_once(self.construir_interface, 0)
    
    def construir_interface(self, dt=None):
        """Constrói a interface da tela de código de recuperação"""
        # Limpa qualquer conteúdo anterior
        self.clear_widgets()
        
        # Layout principal
        main_layout = BoxLayout(orientation='vertical', padding=30)
        
        # Título
        titulo = Label(
            text="Código de Recuperação",
            font_size=24,
            bold=True,
            color=[0.05, 0.15, 0.35, 1],
            size_hint_y=0.1,
            halign='center'
        )
        main_layout.add_widget(titulo)
        
        # Espaço
        main_layout.add_widget(Widget(size_hint_y=0.07))
        
        # Instruções
        tempo_restante = max(0, int(self.tempo_expiracao - time.time()))
        minutos = tempo_restante // 60
        segundos = tempo_restante % 60
        
        self.instrucoes = Label(  # ✅ CORREÇÃO: Armazenar referência para atualização
            text=f"Digite o código de 6 dígitos enviado para seu email. Tempo restante: {minutos:02d}:{segundos:02d}",
            color=[0.05, 0.15, 0.35, 1],
            size_hint_y=0.1,
            halign='center',
            valign='middle'
        )
        self.instrucoes.bind(size=self.instrucoes.setter('text_size'))
        main_layout.add_widget(self.instrucoes)
        
        # Campo Código
        label_codigo = Label(
            text="Código",
            color=[0.05, 0.15, 0.35, 1],
            size_hint_y=None,
            height=30,
            halign='left'
        )
        main_layout.add_widget(label_codigo)
        
        # ✅ CORREÇÃO: Removido o input_filter='int'
        self.input_codigo = TextInput(
            multiline=False,
            font_size=16,
            size_hint_y=None,
            height=40
        )
        main_layout.add_widget(self.input_codigo)
        
        # Espaço
        main_layout.add_widget(Widget(size_hint_y=0.07))
        
        # Botão Verificar
        btn_verificar = Button(
            text="VERIFICAR CÓDIGO",
            background_color=[0.05, 0.15, 0.35, 1],
            color=[1, 1, 1, 1],
            size_hint_y=None,
            height="50dp"
        )
        btn_verificar.bind(on_release=self.verificar_codigo)
        main_layout.add_widget(btn_verificar)
        
        # Botão Reenviar Código
        btn_reenviar = Button(
            text="REENVIAR CÓDIGO",
            background_color=[0.9, 0.9, 0.9, 1],
            color=[0, 0, 0, 1],
            size_hint_y=None,
            height="50dp"
        )
        btn_reenviar.bind(on_release=self.reenviar_codigo)
        main_layout.add_widget(btn_reenviar)
        
        # Botão Voltar
        btn_voltar = Button(
            text="Voltar",
            background_color=[0.7, 0.7, 0.7, 1],
            color=[0, 0, 0, 1],
            size_hint_y=None,
            height="50dp",
            pos_hint={'center_x': 0.5}
        )
        btn_voltar.bind(on_release=self.voltar_para_recuperar_senha)
        main_layout.add_widget(btn_voltar)
        
        self.add_widget(main_layout)
        
        # Atualiza o contador de tempo
        Clock.schedule_interval(self.atualizar_tempo, 1)
    
    def atualizar_tempo(self, dt):
        """Atualiza o contador de tempo restante"""
        tempo_restante = max(0, int(self.tempo_expiracao - time.time()))
        
        if tempo_restante <= 0:
            # O tempo expirou
            self.mostrar_erro("O código expirou. Por favor, solicite um novo código.")
            Clock.unschedule(self.atualizar_tempo)
            return
        
        minutos = tempo_restante // 60
        segundos = tempo_restante % 60
        
        if hasattr(self, 'instrucoes'):
            self.instrucoes.text = f"Digite o código de 6 dígitos enviado para seu email. Tempo restante: {minutos:02d}:{segundos:02d}"
    
    def verificar_codigo(self, instance):
        """Confere o código digitado com o servidor"""
        codigo_digitado = self.input_codigo.text.strip()

        if len(codigo_digitado) != 6 or not codigo_digitado.isdigit():
            self.mostrar_erro("Digite o código de 6 dígitos enviado para seu email.")
            return

        sucesso, mensagem = api.verificar_codigo(self.email, codigo_digitado)
        if sucesso:
            self.codigo = codigo_digitado  # a nova senha só é aceita com este código
            self.ir_para_nova_senha()
        else:
            self.mostrar_erro(mensagem)

    def reenviar_codigo(self, instance):
        """Pede ao servidor um novo código (invalida o anterior)"""
        sucesso, mensagem = api.recuperar_senha(self.email)
        if sucesso:
            self.tempo_expiracao = time.time() + 600
            self.mostrar_sucesso(f"Se o email estiver cadastrado, enviamos um novo código para {self.email}.")
        else:
            self.mostrar_erro(mensagem)

    def ir_para_nova_senha(self):
        """Vai para a tela de nova senha"""
        screen = self.manager.get_screen('professor_nova_senha')
        screen.email = self.email
        screen.codigo = self.codigo
        self.manager.current = 'professor_nova_senha'
    
    def mostrar_erro(self, mensagem):
        """Mostra uma mensagem de erro"""
        from kivy.uix.popup import Popup
        popup = Popup(
            title='Erro',
            content=Label(text=mensagem),
            size_hint=(0.8, 0.3)
        )
        popup.open()
    
    def mostrar_sucesso(self, mensagem):
        """Mostra uma mensagem de sucesso"""
        from kivy.uix.popup import Popup
        popup = Popup(
            title='Sucesso',
            content=Label(text=mensagem),
            size_hint=(0.8, 0.3)
        )
        popup.open()
    
    def voltar_para_recuperar_senha(self, instance):
        """Volta para a tela de recuperação de senha"""
        self.manager.current = 'professor_recuperar_senha'