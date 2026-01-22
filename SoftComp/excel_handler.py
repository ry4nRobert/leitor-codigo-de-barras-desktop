import pandas as pd
from datetime import datetime
import os

class ExcelExporter:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        
    def exportar_movimentacoes_diarias(self, data=None):
        """Exporta movimentações de um dia específico"""
        if data is None:
            data = datetime.now().strftime('%Y-%m-%d')
            
        conn = self.db_manager.get_connection()
        
        query = '''
            SELECT 
                data_hora as "Data/Hora",
                serial as "Serial",
                movimento as "Movimento",
                cliente_nome as "Cliente",
                cliente_telefone as "Telefone",
                cliente_email as "E-mail"
            FROM movimentacoes 
            WHERE DATE(data_hora) = ?
            ORDER BY data_hora DESC
        '''
        
        df = pd.read_sql_query(query, conn, params=(data,))
        conn.close()
        
        return df
        
    def gerar_relatorio_operacional(self):
        """Gera relatório operacional completo"""
        # Dados básicos
        dados = {
            'geracao': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'radios_ativos': self._contar_radios_ativos(),
            'radios_disponiveis': self._contar_radios_disponiveis(),
            'total_movimentacoes': self._contar_total_movimentacoes(),
            'movimentacoes_hoje': self._contar_movimentacoes_hoje()
        }
        
        return dados
        
    def _contar_radios_ativos(self):
        """Conta rádios em uso"""
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM radios WHERE status = 'em_uso'")
        count = cursor.fetchone()[0]
        conn.close()
        return count
        
    def _contar_radios_disponiveis(self):
        """Conta rádios disponíveis"""
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM radios WHERE status = 'disponivel'")
        count = cursor.fetchone()[0]
        conn.close()
        return count
        
    def _contar_total_movimentacoes(self):
        """Conta total de movimentações"""
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM movimentacoes")
        count = cursor.fetchone()[0]
        conn.close()
        return count
        
    def _contar_movimentacoes_hoje(self):
        """Conta movimentações de hoje"""
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        data_hoje = datetime.now().strftime('%Y-%m-%d')
        cursor.execute("SELECT COUNT(*) FROM movimentacoes WHERE DATE(data_hora) = ?", (data_hoje,))
        count = cursor.fetchone()[0]
        conn.close()
        return count
        
    def criar_backup(self, diretorio='backups'):
        """Cria backup completo do banco de dados"""
        if not os.path.exists(diretorio):
            os.makedirs(diretorio)
            
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = os.path.join(diretorio, f'backup_radios_{timestamp}.xlsx')
        
        try:
            # Exporta todos os dados para Excel
            self.db_manager.exportar_excel(filename)
            
            # Cria também backup do SQLite
            import shutil
            shutil.copy2('radio_management.db', 
                        os.path.join(diretorio, f'backup_radios_{timestamp}.db'))
            
            return filename
            
        except Exception as e:
            raise Exception(f"Erro ao criar backup: {str(e)}")