# screens/professor_recuperar_senha.py
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.clock import Clock
import re
import time
import logging
from services.api_client import api

# Configurar logging
logger = logging.getLogger('degeo_app')

class ProfessorRecuperarSenhaScreen(Screen):
    def __init__(self, **kwargs):
        super(ProfessorRecuperarSenhaScreen, self).__init__(**kwargs)
        self.name = "professor_recuperar_senha"
        self.email = ""
    
    def on_enter(self, *args):
        """Método chamado quando a tela é exibida"""
        logger.info("Entrando na tela de recuperação de senha")
        Clock.schedule_once(self.construir_interface, 0)
    
    def construir_interface(self, dt=None):
        """Constrói a interface da tela de recuperação de senha"""
        logger.debug("Construindo interface de recuperação de senha")
        
        # Limpa qualquer conteúdo anterior
        self.clear_widgets()
        
        # Layout principal
        main_layout = BoxLayout(orientation='vertical', padding=30)
        
        # Título
        titulo = Label(
            text="Recuperar Senha",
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
        instrucoes = Label(
            text="Digite seu email cadastrado para recuperar sua senha.",
            color=[0.05, 0.15, 0.35, 1],
            size_hint_y=0.1,
            halign='center',
            valign='middle'
        )
        instrucoes.bind(size=instrucoes.setter('text_size'))
        main_layout.add_widget(instrucoes)
        
        # Campo Email
        label_email = Label(
            text="Email",
            color=[0.05, 0.15, 0.35, 1],
            size_hint_y=None,
            height=30,
            halign='left'
        )
        main_layout.add_widget(label_email)
        
        self.input_email = TextInput(
            multiline=False,
            font_size=16,
            size_hint_y=None,
            height=40
        )
        main_layout.add_widget(self.input_email)
        
        # Espaço
        main_layout.add_widget(Widget(size_hint_y=0.07))
        
        # Botão Enviar Código
        btn_enviar = Button(
            text="ENVIAR CÓDIGO",
            background_color=[0.05, 0.15, 0.35, 1],
            color=[1, 1, 1, 1],
            size_hint_y=None,
            height="50dp"
        )
        btn_enviar.bind(on_release=self.enviar_codigo)
        main_layout.add_widget(btn_enviar)
        
        # Botão Voltar
        btn_voltar = Button(
            text="Voltar",
            background_color=[0.7, 0.7, 0.7, 1],
            color=[0, 0, 0, 1],
            size_hint_y=None,
            height="50dp",
            pos_hint={'center_x': 0.5}
        )
        btn_voltar.bind(on_release=self.voltar_para_login)
        main_layout.add_widget(btn_voltar)
        
        self.add_widget(main_layout)
    
    def validar_email(self, email):
        """Valida o formato do email"""
        regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
        return re.match(regex, email) is not None
    
    def enviar_codigo(self, instance):
        """Pede ao servidor que envie o código de recuperação por e-mail"""
        self.email = self.input_email.text.strip().lower()

        if not self.email:
            self.mostrar_erro("O email não pode estar vazio")
            return

        if not self.validar_email(self.email):
            self.mostrar_erro("Formato de email inválido")
            return

        sucesso, mensagem = api.recuperar_senha(self.email)
        if not sucesso:
            self.mostrar_erro(mensagem)
            return

        # O servidor responde igual exista ou não o e-mail (por segurança)
        screen = self.manager.get_screen('professor_codigo_recuperacao')
        screen.email = self.email
        screen.codigo = ""
        screen.tempo_expiracao = time.time() + 600  # só para o contador na tela; quem valida é o servidor
        self.manager.current = 'professor_codigo_recuperacao'

    def mostrar_erro(self, mensagem):
        """Mostra uma mensagem de erro"""
        logger.error(f"Mensagem de erro exibida: {mensagem}")
        from kivy.uix.popup import Popup
        popup = Popup(
            title='Erro',
            content=Label(text=mensagem),
            size_hint=(0.8, 0.3)
        )
        popup.open()
    
    def voltar_para_login(self, instance):
        """Volta para a tela de login"""
        logger.info("Voltando para a tela de login")
        self.manager.current = 'login'