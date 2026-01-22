import sqlite3
import pandas as pd
from datetime import datetime
import os
import threading

class DatabaseManager:
    def __init__(self, db_name='radio_management.db'):
        self.db_name = db_name
        self.lock = threading.Lock()
        self.init_database()
        
    def init_database(self):
        """Inicializa o banco de dados otimizado"""
        with self.lock:
            conn = sqlite3.connect(self.db_name, check_same_thread=False)
            cursor = conn.cursor()
            
            # Configurações de performance
            cursor.execute('PRAGMA journal_mode = WAL')
            cursor.execute('PRAGMA synchronous = NORMAL')
            cursor.execute('PRAGMA cache_size = -2000')
            
            # Tabelas otimizadas
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS clientes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    telefone TEXT NOT NULL,
                    email TEXT NOT NULL,
                    data_cadastro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(email)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS radios (
                    serial TEXT PRIMARY KEY,
                    cliente_id INTEGER,
                    data_saida TIMESTAMP,
                    data_retorno TIMESTAMP,
                    status TEXT DEFAULT 'disponivel',
                    FOREIGN KEY (cliente_id) REFERENCES clientes (id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS movimentacoes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    serial TEXT NOT NULL,
                    movimento TEXT NOT NULL,
                    data_hora TIMESTAMP NOT NULL,
                    cliente_nome TEXT,
                    cliente_telefone TEXT,
                    cliente_email TEXT
                )
            ''')
            
            # Índices otimizados
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_radios_status ON radios (status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_movimentacoes_serial_data ON movimentacoes (serial, data_hora DESC)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_movimentacoes_data ON movimentacoes (data_hora DESC)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_clientes_email ON clientes (email)')
            
            conn.commit()
            conn.close()
    
    def get_connection(self):
        """Retorna conexão thread-safe"""
        return sqlite3.connect(self.db_name, check_same_thread=False, timeout=10)
        
    def registrar_saida(self, serial, cliente_info):
        """Registra a saída de um rádio"""
        with self.lock:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            try:
                # Verifica se o rádio já está em uso
                cursor.execute('SELECT status FROM radios WHERE serial = ?', (serial,))
                radio = cursor.fetchone()
                
                if radio and radio[0] == 'em_uso':
                    return {
                        'success': False,
                        'error': f'Rádio {serial} já está em uso!'
                    }
                
                # Insere ou atualiza cliente
                cursor.execute('''
                    INSERT OR REPLACE INTO clientes (nome, telefone, email)
                    VALUES (?, ?, ?)
                ''', (cliente_info['nome'], cliente_info['telefone'], cliente_info['email']))
                
                cliente_id = cursor.lastrowid
                
                # Atualiza registro do rádio
                data_atual = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                cursor.execute('''
                    INSERT OR REPLACE INTO radios (serial, cliente_id, data_saida, status)
                    VALUES (?, ?, ?, 'em_uso')
                ''', (serial, cliente_id, data_atual))
                
                # Registra no histórico
                cursor.execute('''
                    INSERT INTO movimentacoes 
                    (serial, movimento, data_hora, cliente_nome, cliente_telefone, cliente_email)
                    VALUES (?, 'SAÍDA', ?, ?, ?, ?)
                ''', (serial, data_atual, cliente_info['nome'], cliente_info['telefone'], cliente_info['email']))
                
                conn.commit()
                
                return {
                    'success': True,
                    'serial': serial,
                    'cliente': cliente_info['nome'],
                    'telefone': cliente_info['telefone'],
                    'email': cliente_info['email'],
                    'data_hora': data_atual
                }
                
            except Exception as e:
                conn.rollback()
                return {
                    'success': False,
                    'error': str(e)
                }
                
            finally:
                conn.close()
                
    def registrar_retorno(self, serial):
        """Registra o retorno de um rádio"""
        with self.lock:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            try:
                # Verifica se o rádio existe e está em uso
                cursor.execute('''
                    SELECT r.serial, c.nome, c.telefone, c.email 
                    FROM radios r
                    LEFT JOIN clientes c ON r.cliente_id = c.id
                    WHERE r.serial = ? AND r.status = 'em_uso'
                ''', (serial,))
                
                radio = cursor.fetchone()
                
                if not radio:
                    return {
                        'success': False,
                        'error': f'Rádio {serial} não encontrado ou não está em uso!'
                    }
                
                # Atualiza status do rádio
                data_atual = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                cursor.execute('''
                    UPDATE radios 
                    SET status = 'disponivel', data_retorno = ?
                    WHERE serial = ?
                ''', (data_atual, serial))
                
                # Registra no histórico
                cursor.execute('''
                    INSERT INTO movimentacoes 
                    (serial, movimento, data_hora, cliente_nome, cliente_telefone, cliente_email)
                    VALUES (?, 'RETORNO', ?, ?, ?, ?)
                ''', (serial, data_atual, radio[1], radio[2], radio[3]))
                
                conn.commit()
                
                return {
                    'success': True,
                    'serial': serial,
                    'cliente': radio[1] or 'N/A',
                    'telefone': radio[2] or 'N/A',
                    'email': radio[3] or 'N/A',
                    'data_hora': data_atual
                }
                
            except Exception as e:
                conn.rollback()
                return {
                    'success': False,
                    'error': str(e)
                }
                
            finally:
                conn.close()
                
    def get_historico_radio(self, serial):
        """Retorna o histórico completo de um rádio"""
        conn = self.get_connection()
        
        query = '''
            SELECT 
                data_hora as "Data/Hora",
                movimento as "Movimento",
                cliente_nome as "Cliente",
                cliente_telefone as "Telefone",
                cliente_email as "E-mail"
            FROM movimentacoes 
            WHERE serial = ?
            ORDER BY data_hora DESC
        '''
        
        try:
            df = pd.read_sql_query(query, conn, params=(serial,))
            return df
        except Exception as e:
            print(f"Erro ao buscar histórico: {e}")
            return pd.DataFrame()
        finally:
            conn.close()
            
    def get_todos_dados(self):
        """Retorna todos os dados para exportação"""
        conn = self.get_connection()
        
        query = '''
            SELECT 
                r.serial as "Serial",
                c.nome as "Cliente",
                c.telefone as "Telefone",
                c.email as "E-mail",
                r.data_saida as "Data Saída",
                r.data_retorno as "Data Retorno",
                CASE 
                    WHEN r.status = 'em_uso' THEN 'EM USO'
                    ELSE 'DISPONÍVEL'
                END as "Status"
            FROM radios r
            LEFT JOIN clientes c ON r.cliente_id = c.id
            ORDER BY r.data_saida DESC
        '''
        
        try:
            df = pd.read_sql_query(query, conn)
            return df
        except Exception as e:
            print(f"Erro ao buscar todos os dados: {e}")
            return pd.DataFrame()
        finally:
            conn.close()
            
    def get_movimentacoes_recentes(self, limit=50):
        """Retorna as movimentações mais recentes"""
        conn = self.get_connection()
        
        query = '''
            SELECT 
                data_hora as "Data/Hora",
                serial as "Serial",
                cliente_nome as "Cliente",
                cliente_telefone as "Telefone",
                movimento as "Movimento"
            FROM movimentacoes 
            ORDER BY data_hora DESC
            LIMIT ?
        '''
        
        try:
            df = pd.read_sql_query(query, conn, params=(limit,))
            return df
        except Exception as e:
            print(f"Erro ao buscar movimentações recentes: {e}")
            return pd.DataFrame()
        finally:
            conn.close()
            
    def buscar_radio(self, serial):
        """Busca informações de um rádio"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT 
                    r.serial,
                    c.nome,
                    c.telefone,
                    c.email,
                    r.data_saida,
                    r.status
                FROM radios r
                LEFT JOIN clientes c ON r.cliente_id = c.id
                WHERE r.serial = ?
            ''', (serial,))
            
            result = cursor.fetchone()
            
            if result:
                return {
                    'serial': result[0],
                    'cliente': result[1] or 'N/A',
                    'telefone': result[2] or 'N/A',
                    'email': result[3] or 'N/A',
                    'data_saida': result[4] or 'N/A',
                    'status': 'EM USO' if result[5] == 'em_uso' else 'DISPONÍVEL'
                }
            return None
        except Exception as e:
            print(f"Erro ao buscar rádio: {e}")
            return None
        finally:
            conn.close()
            
    def exportar_excel(self, filename):
        """Exporta todos os dados para Excel"""
        try:
            # Cria um writer do pandas
            with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                # Exporta rádios
                radios_df = self.get_todos_dados()
                radios_df.to_excel(writer, sheet_name='Rádios', index=False)
                
                # Exporta histórico
                historico_query = '''
                    SELECT 
                        data_hora as "Data/Hora",
                        serial as "Serial",
                        movimento as "Movimento",
                        cliente_nome as "Cliente",
                        cliente_telefone as "Telefone",
                        cliente_email as "E-mail"
                    FROM movimentacoes 
                    ORDER BY data_hora DESC
                '''
                
                conn = self.get_connection()
                historico_df = pd.read_sql_query(historico_query, conn)
                conn.close()
                historico_df.to_excel(writer, sheet_name='Histórico', index=False)
                
                # Exporta clientes
                clientes_query = '''
                    SELECT 
                        nome as "Nome",
                        telefone as "Telefone",
                        email as "E-mail",
                        data_cadastro as "Data Cadastro"
                    FROM clientes 
                    ORDER BY data_cadastro DESC
                '''
                
                conn = self.get_connection()
                clientes_df = pd.read_sql_query(clientes_query, conn)
                conn.close()
                clientes_df.to_excel(writer, sheet_name='Clientes', index=False)
                
                # Ajusta largura das colunas
                for sheet_name in writer.sheets:
                    worksheet = writer.sheets[sheet_name]
                    for column in worksheet.columns:
                        max_length = 0
                        column_letter = column[0].column_letter
                        for cell in column:
                            try:
                                if len(str(cell.value)) > max_length:
                                    max_length = len(str(cell.value))
                            except:
                                pass
                        adjusted_width = min(max_length + 2, 30)
                        worksheet.column_dimensions[column_letter].width = adjusted_width
            
            return filename
            
        except Exception as e:
            raise Exception(f"Erro ao exportar Excel: {str(e)}")
            
    def verificar_serial_em_uso(self, serial):
        """Verifica se um serial está em uso"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT status FROM radios WHERE serial = ?', (serial,))
            result = cursor.fetchone()
            return result and result[0] == 'em_uso'
        finally:
            conn.close()