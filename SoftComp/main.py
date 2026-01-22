import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkinter.font as tkFont
from datetime import datetime
import threading
import queue
import time
import re
from database import DatabaseManager
from excel_handler import ExcelExporter

class RadioManagementApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Sistema de Gerenciamento de Rádios - Controle de Saída/Retorno")
        self.root.geometry("1200x700")
        
        # Configurar proteção contra travamento
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Inicializa banco de dados em thread separada
        self.db = None
        self.db_ready = False
        self.db_queue = queue.Queue()
        
        # Configurações
        self.current_mode = "saida"
        self.scanner_queue = queue.Queue()
        self.processing = False
        
        # Configura fonte
        self.custom_font = tkFont.Font(family="Arial", size=10)
        self.title_font = tkFont.Font(family="Arial", size=14, weight="bold")
        
        # Configurar interface primeiro
        self.setup_ui()
        
        # Inicializar banco de dados em thread separada
        self.init_database_async()
        
        # Configurar scanner
        self.setup_scanner_listener()
        
    def init_database_async(self):
        """Inicializa o banco de dados em thread separada"""
        def init_db():
            try:
                self.db = DatabaseManager()
                self.db_ready = True
                # Carregar histórico inicial após BD estar pronto
                self.root.after(100, self.carregar_historico_inicial)
            except Exception as e:
                print(f"Erro ao inicializar banco de dados: {e}")
                messagebox.showerror("Erro", f"Falha ao inicializar banco de dados: {e}")
        
        thread = threading.Thread(target=init_db, daemon=True)
        thread.start()
        
    def setup_ui(self):
        # Frame principal
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configura expansão
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        # Título
        title_label = ttk.Label(
            main_frame, 
            text="📻 SISTEMA DE CONTROLE DE RÁDIOS PARA EVENTOS", 
            font=self.title_font,
            foreground="#2c3e50"
        )
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # Indicador de status do sistema
        self.status_indicator = ttk.Label(main_frame, text="🔄 Inicializando...", foreground="orange")
        self.status_indicator.grid(row=1, column=0, columnspan=3, pady=(0, 10))
        
        # Frame de controle de modo
        mode_frame = ttk.LabelFrame(main_frame, text="Modo de Operação", padding="10")
        mode_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 20))
        
        self.mode_var = tk.StringVar(value="saida")
        
        ttk.Radiobutton(
            mode_frame, 
            text="📤 Registrar Saída (Venda/Aluguel)", 
            variable=self.mode_var, 
            value="saida",
            command=self.on_mode_change
        ).grid(row=0, column=0, padx=20, pady=5)
        
        ttk.Radiobutton(
            mode_frame, 
            text="📥 Registrar Retorno (Devolução)", 
            variable=self.mode_var, 
            value="retorno",
            command=self.on_mode_change
        ).grid(row=0, column=1, padx=20, pady=5)
        
        # Frame de informações do cliente
        self.cliente_frame = ttk.LabelFrame(main_frame, text="Informações do Cliente", padding="10")
        self.cliente_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 20))
        
        # Campos do cliente
        ttk.Label(self.cliente_frame, text="Nome:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.nome_entry = ttk.Entry(self.cliente_frame, width=40)
        self.nome_entry.grid(row=0, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        ttk.Label(self.cliente_frame, text="Telefone:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.telefone_entry = ttk.Entry(self.cliente_frame, width=40)
        self.telefone_entry.grid(row=1, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        ttk.Label(self.cliente_frame, text="E-mail:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.email_entry = ttk.Entry(self.cliente_frame, width=40)
        self.email_entry.grid(row=2, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        # Frame de leitura do serial
        serial_frame = ttk.LabelFrame(main_frame, text="Leitura do Código de Barras", padding="10")
        serial_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 20))
        
        serial_frame.columnconfigure(1, weight=1)
        
        ttk.Label(serial_frame, text="Número Serial:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.serial_entry = ttk.Entry(serial_frame, width=50, font=("Arial", 12))
        self.serial_entry.grid(row=0, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        self.serial_entry.bind('<Return>', self.processar_serial)
        self.serial_entry.bind('<KeyRelease>', self.on_serial_keyrelease)
        
        self.scan_button = ttk.Button(
            serial_frame, 
            text="🔍 Aguardando BD...", 
            command=self.processar_serial,
            state="disabled"
        )
        self.scan_button.grid(row=0, column=2, padx=10, pady=5)
        
        # Frame de status
        status_frame = ttk.LabelFrame(main_frame, text="Status da Operação", padding="10")
        status_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 20))
        
        status_frame.columnconfigure(0, weight=1)
        status_frame.rowconfigure(0, weight=1)
        
        self.status_text = tk.Text(status_frame, height=8, width=80, font=("Courier", 10))
        self.status_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        scrollbar = ttk.Scrollbar(status_frame, orient="vertical", command=self.status_text.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.status_text.configure(yscrollcommand=scrollbar.set)
        
        # Frame de histórico
        history_frame = ttk.LabelFrame(main_frame, text="Histórico Recente", padding="10")
        history_frame.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        history_frame.columnconfigure(0, weight=1)
        history_frame.rowconfigure(0, weight=1)
        
        columns = ("Data/Hora", "Serial", "Cliente", "Telefone", "Movimento")
        self.history_tree = ttk.Treeview(history_frame, columns=columns, show="headings", height=8)
        
        for col in columns:
            self.history_tree.heading(col, text=col)
            self.history_tree.column(col, width=150)
        
        self.history_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        history_scrollbar = ttk.Scrollbar(history_frame, orient="vertical", command=self.history_tree.yview)
        history_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.history_tree.configure(yscrollcommand=history_scrollbar.set)
        
        # Frame de botões
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=7, column=0, columnspan=3, pady=20)
        
        self.export_button = ttk.Button(
            button_frame, 
            text="📊 Exportar para Excel", 
            command=self.exportar_excel,
            state="disabled"
        )
        self.export_button.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="🗑️ Limpar Campos", 
            command=self.limpar_campos
        ).pack(side=tk.LEFT, padx=5)
        
        self.history_button = ttk.Button(
            button_frame, 
            text="📋 Histórico Completo", 
            command=self.ver_historico_completo,
            state="disabled"
        )
        self.history_button.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="🔍 Buscar Rádio", 
            command=self.buscar_informacoes_radio
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="❌ Sair", 
            command=self.on_closing
        ).pack(side=tk.LEFT, padx=5)
        
        # Atualiza interface inicial
        self.on_mode_change()
        
        # Verificar status do BD periodicamente
        self.check_database_status()
        
    def check_database_status(self):
        """Verifica periodicamente se o BD está pronto"""
        if self.db_ready:
            self.status_indicator.config(text="✅ Sistema Pronto", foreground="green")
            self.scan_button.config(text="🔍 Processar Leitura (Enter)", state="normal")
            self.export_button.config(state="normal")
            self.history_button.config(state="normal")
        else:
            self.root.after(500, self.check_database_status)
        
    def on_mode_change(self):
        """Atualiza interface quando o modo muda"""
        mode = self.mode_var.get()
        
        if mode == "saida":
            self.cliente_frame.grid()
            self.scan_button.config(text="🔍 Registrar Saída (Enter)")
        else:
            self.cliente_frame.grid_remove()
            self.scan_button.config(text="🔍 Registrar Retorno (Enter)")
            
        self.limpar_campos()
        
    def on_serial_keyrelease(self, event):
        """Processa entrada automática do scanner"""
        if event.keysym == 'Return' and not self.processing:
            self.processar_serial()
            
    def setup_scanner_listener(self):
        """Configura listener para o scanner em thread separada"""
        def scanner_listener():
            while True:
                try:
                    time.sleep(0.1)  # Evita uso excessivo de CPU
                except Exception:
                    pass
                
        thread = threading.Thread(target=scanner_listener, daemon=True)
        thread.start()
        
    def processar_serial(self, event=None):
        """Processa o número serial lido"""
        if not self.db_ready:
            messagebox.showwarning("Aviso", "Banco de dados ainda não está pronto. Aguarde...")
            return
            
        if self.processing:
            return
            
        serial = self.serial_entry.get().strip()
        
        if not serial:
            messagebox.showwarning("Aviso", "Por favor, leia o código de barras ou digite o número serial.")
            return
            
        self.processing = True
        self.scan_button.config(state="disabled", text="🔄 Processando...")
        
        mode = self.mode_var.get()
        
        # Executa em thread separada para não travar a interface
        if mode == "saida":
            thread = threading.Thread(target=self.registrar_saida_thread, args=(serial,), daemon=True)
        else:
            thread = threading.Thread(target=self.registrar_retorno_thread, args=(serial,), daemon=True)
        
        thread.start()
        
    def registrar_saida_thread(self, serial):
        """Thread para registrar saída"""
        try:
            # Valida campos do cliente na thread principal
            nome = self.nome_entry.get().strip()
            telefone = self.telefone_entry.get().strip()
            email = self.email_entry.get().strip()
            
            if not all([nome, telefone, email]):
                self.root.after(0, lambda: messagebox.showwarning("Aviso", "Preencha todas as informações do cliente."))
                return
                
            if not self.validar_email(email):
                self.root.after(0, lambda: messagebox.showwarning("Aviso", "E-mail inválido."))
                return
                
            cliente_info = {
                'nome': nome,
                'telefone': telefone,
                'email': email
            }
            
            # Registra no banco de dados (operação que pode ser lenta)
            resultado = self.db.registrar_saida(serial, cliente_info)
            
            # Atualiza interface na thread principal
            if resultado['success']:
                self.root.after(0, lambda: self.atualizar_status(resultado, "SAÍDA"))
                self.root.after(0, lambda: self.atualizar_historico(resultado, "📤 Saída"))
                self.root.after(0, self.limpar_campos_serial)
                self.root.after(0, lambda: self.serial_entry.focus())
            else:
                self.root.after(0, lambda: messagebox.showerror("Erro", f"Erro ao registrar saída: {resultado['error']}"))
                
        except Exception as exc:
            error_msg = str(exc)
            self.root.after(0, lambda msg=error_msg: messagebox.showerror("Erro", f"Erro inesperado: {msg}"))
        finally:
            self.root.after(0, self.finalizar_processamento)
        
    def registrar_retorno_thread(self, serial):
        """Thread para registrar retorno"""
        try:
            resultado = self.db.registrar_retorno(serial)
            
            if resultado['success']:
                self.root.after(0, lambda: self.atualizar_status(resultado, "RETORNO"))
                self.root.after(0, lambda: self.atualizar_historico(resultado, "📥 Retorno"))
                self.root.after(0, self.limpar_campos_serial)
                self.root.after(0, lambda: self.serial_entry.focus())
            else:
                self.root.after(0, lambda: messagebox.showerror("Erro", f"Erro ao registrar retorno: {resultado['error']}"))
                
        except Exception as exc:
            error_msg = str(exc)
            self.root.after(0, lambda msg=error_msg: messagebox.showerror("Erro", f"Erro inesperado: {msg}"))
        finally:
            self.root.after(0, self.finalizar_processamento)
            
    def finalizar_processamento(self):
        """Finaliza o processamento e reabilita botões"""
        self.processing = False
        if self.db_ready:
            self.scan_button.config(state="normal", text="🔍 Processar Leitura (Enter)")
        
    def atualizar_status(self, dados, operacao):
        """Atualiza a caixa de status"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        status_msg = f"""
╔══════════════════════════════════════════════════════════════╗
║ {operacao} REGISTRADA - {timestamp}
╠══════════════════════════════════════════════════════════════╣
║ Serial: {dados['serial']}
║ Cliente: {dados['cliente']}
║ Telefone: {dados['telefone']}
║ E-mail: {dados['email']}
║ Data/Hora: {dados['data_hora']}
╚══════════════════════════════════════════════════════════════╝

"""
        
        # Insere no início
        self.status_text.insert('1.0', status_msg)
        
    def atualizar_historico(self, dados, movimento):
        """Atualiza o histórico recente"""
        valores = (
            dados['data_hora'],
            dados['serial'],
            dados['cliente'],
            dados['telefone'],
            movimento
        )
        
        # Insere no início da lista
        self.history_tree.insert('', 0, values=valores)
        
        # Limita a 50 itens no histórico
        items = self.history_tree.get_children()
        if len(items) > 50:
            for item in items[50:]:
                self.history_tree.delete(item)
                
    def carregar_historico_inicial(self):
        """Carrega histórico inicial em thread separada"""
        def carregar():
            try:
                if hasattr(self.db, 'get_movimentacoes_recentes'):
                    df = self.db.get_movimentacoes_recentes(20)
                    
                    for _, row in df.iterrows():
                        valores = (
                            row['Data/Hora'],
                            row['Serial'],
                            row['Cliente'],
                            row['Telefone'],
                            '📤 Saída' if row['Movimento'] == 'SAÍDA' else '📥 Retorno'
                        )
                        self.history_tree.insert('', 'end', values=valores)
            except Exception as e:
                print(f"Erro ao carregar histórico: {e}")
        
        thread = threading.Thread(target=carregar, daemon=True)
        thread.start()
        
    def buscar_informacoes_radio(self):
        """Busca informações de um rádio para verificação"""
        if not self.db_ready:
            messagebox.showwarning("Aviso", "Banco de dados ainda não está pronto.")
            return
            
        serial = self.serial_entry.get().strip()
        
        if not serial:
            messagebox.showwarning("Aviso", "Digite ou leia um número serial.")
            return
        
        # Executa busca em thread separada
        def buscar():
            try:
                info = self.db.buscar_radio(serial)
                
                if info:
                    message = f"""
Serial: {info['serial']}
Status: {info['status']}
Cliente: {info['cliente']}
Telefone: {info['telefone']}
E-mail: {info['email']}
Data Saída: {info['data_saida']}
"""
                    self.root.after(0, lambda: messagebox.showinfo("Informações do Rádio", message))
                else:
                    self.root.after(0, lambda: messagebox.showinfo("Informações do Rádio", f"Rádio {serial} não encontrado no sistema."))
            except Exception as exc:
                error_msg = str(exc)
                self.root.after(0, lambda msg=error_msg: messagebox.showerror("Erro", f"Erro na busca: {msg}"))
        
        thread = threading.Thread(target=buscar, daemon=True)
        thread.start()
        
    def limpar_campos(self):
        """Limpa todos os campos"""
        self.nome_entry.delete(0, tk.END)
        self.telefone_entry.delete(0, tk.END)
        self.email_entry.delete(0, tk.END)
        self.limpar_campos_serial()
        
    def limpar_campos_serial(self):
        """Limpa apenas o campo serial"""
        self.serial_entry.delete(0, tk.END)
        
    def exportar_excel(self):
        """Exporta dados para Excel em thread separada"""
        if not self.db_ready:
            messagebox.showwarning("Aviso", "Banco de dados ainda não está pronto.")
            return
            
        def exportar():
            try:
                filename = filedialog.asksaveasfilename(
                    defaultextension=".xlsx",
                    filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
                    initialfile=f"movimentacoes_radios_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
                )
                
                if filename:
                    self.root.after(0, lambda: self.export_button.config(state="disabled", text="📊 Exportando..."))
                    
                    caminho = self.db.exportar_excel(filename)
                    
                    self.root.after(0, lambda: messagebox.showinfo("Sucesso", f"Dados exportados para:\n{caminho}"))
            except Exception as exc:
                error_msg = str(exc)
                self.root.after(0, lambda msg=error_msg: messagebox.showerror("Erro", f"Erro ao exportar: {msg}"))
            finally:
                self.root.after(0, lambda: self.export_button.config(state="normal", text="📊 Exportar para Excel"))
        
        thread = threading.Thread(target=exportar, daemon=True)
        thread.start()
            
    def ver_historico_completo(self):
        """Abre janela com histórico completo"""
        if not self.db_ready:
            messagebox.showwarning("Aviso", "Banco de dados ainda não está pronto.")
            return
            
        serial = self.serial_entry.get().strip()
        
        if not serial:
            messagebox.showwarning("Aviso", "Digite um número serial para ver o histórico.")
            return
            
        # Executa busca em thread separada
        def mostrar_historico():
            try:
                df = self.db.get_historico_radio(serial)
                
                self.root.after(0, lambda: self.criar_janela_historico(serial, df))
            except Exception as exc:
                error_msg = str(exc)
                self.root.after(0, lambda msg=error_msg: messagebox.showerror("Erro", f"Erro ao buscar histórico: {msg}"))
        
        thread = threading.Thread(target=mostrar_historico, daemon=True)
        thread.start()
        
    def criar_janela_historico(self, serial, df):
        """Cria janela de histórico"""
        historico_window = tk.Toplevel(self.root)
        historico_window.title(f"Histórico - Serial: {serial}")
        historico_window.geometry("900x500")
        
        if df.empty:
            ttk.Label(historico_window, text="Nenhum registro encontrado para este serial.").pack(pady=20)
            return
            
        # Treeview para histórico
        columns = list(df.columns)
        tree = ttk.Treeview(historico_window, columns=columns, show="headings", height=20)
        
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=150)
            
        # Scrollbar
        scrollbar = ttk.Scrollbar(historico_window, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        # Insere dados
        for _, row in df.iterrows():
            tree.insert('', 'end', values=tuple(row))
            
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
    def validar_email(self, email):
        """Valida formato de e-mail"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None
        
    def on_closing(self):
        """Método chamado ao fechar a janela"""
        if self.processing:
            messagebox.showwarning("Aguarde", "Finalize o processamento antes de fechar.")
            return
            
        # Fazer backup antes de sair
        try:
            if self.db_ready:
                exporter = ExcelExporter(self.db)
                backup_file = exporter.criar_backup()
                print(f"Backup criado: {backup_file}")
        except:
            pass
            
        self.root.quit()
        self.root.destroy()

def main():
    root = tk.Tk()
    
    # Configuração para evitar travamentos
    root.update_idletasks()
    
    app = RadioManagementApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()