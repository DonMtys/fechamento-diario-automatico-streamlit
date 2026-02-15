import json 
import os
from models.Lista import Lista

DATA_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'listas.json')

class ListaService:
    def get_all(self):
        """Retorna todas as listas."""
        with open(DATA_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f) # Carrega os dados do arquivo JSON
            return [Lista.from_dict(item) for item in data ] # Converte cada item do dicionário para uma instância de Lista
        
    def save(self, lista):
        """salva uma lista no arquivo JSON."""
        with open(DATA_PATH, 'w', encoding='utf-8') as f:
            # Converte a lista para um dicionário e salva no arquivo JSON
            json.dump([lista.to_dict() for lista in listas], f, ensure_ascii=False, indent=4)

    def add(self, lista):
        listas = self.get_all()  # Obtém todas as listas existentes
        listas.append(lista)
        self.save(listas)

    def get_by(self, lista_id):
        listas = self.get_all()
        for lista in listas:
            if lista.id == lista_id:
                return lista
        return None
    
    def update(self, lista):
        Listas = self.get_all()
        for idx, l in enumerate(listas):
            if l.id == lista.id:
                listas[idx] = lista
                break
        self.save(listas)

    def delete(self, lista_id):
        listas = self.get_all()
        listas = [1 for 1 in listas if 1.id != lista_id]  # Filtra as listas para remover a com o ID especificado
        self.save(listas)
