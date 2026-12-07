import os
import yaml
import networkx as nx
import click
import requests
import zipfile
from io import BytesIO

def download_corpus():
    """Скачивает тестовый корпус prometheus-community/kube-prometheus v0.12.0"""
    url = "https://github.com/prometheus-community/kube-prometheus/archive/refs/tags/v0.12.0.zip"
    print("Скачивание тестового корпуса...")
    response = requests.get(url)
    with zipfile.ZipFile(BytesIO(response.content)) as z:
        z.extractall("./test_corpus")
    print("Корпус успешно загружен в ./test_corpus")

def build_dependency_graph(directory):
    """Парсит YAML и строит граф зависимостей"""
    G = nx.DiGraph()
    resources = {}
    
    # 1. Индексация ресурсов
    for root, _, files in os.walk(directory):
        for file in files:
            if file.endswith(('.yaml', '.yml')):
                filepath = os.path.join(root, file)
                with open(filepath, 'r', encoding='utf-8') as f:
                    try:
                        docs = list(yaml.safe_load_all(f))
                        for i, doc in enumerate(docs):
                            if doc and 'kind' in doc and 'metadata' in doc:
                                name = doc['metadata'].get('name', 'unknown')
                                ns = doc['metadata'].get('namespace', 'default')
                                node_id = f"{doc['kind']}/{ns}/{name}"
                                G.add_node(node_id, file=filepath, doc_index=i)
                                resources[node_id] = doc
                    except yaml.YAMLError:
                        continue

    # 2. Построение ребер (упрощенная эвристика для ConfigMap и Service)
    for node_id, doc in resources.items():
        if doc['kind'] == 'Deployment':
            # Проверка volumes -> ConfigMap
            spec = doc.get('spec', {}).get('template', {}).get('spec', {})
            for vol in spec.get('volumes', []):
                if 'configMap' in vol:
                    cm_name = vol['configMap']['name']
                    cm_id = f"ConfigMap/default/{cm_name}" # Упрощение для демо
                    if cm_id in G.nodes:
                        G.add_edge(node_id, cm_id, type='configmap_ref')
                        
    return G

@click.command()
@click.option('--path', default='./test_corpus/kube-prometheus-0.12.0/manifests', help='Путь к манифестам')
def main(path):
    if not os.path.exists(path):
        download_corpus()
        path = './test_corpus/kube-prometheus-0.12.0/manifests'
        
    print(f"Построение графа зависимостей из: {path}")
    G = build_dependency_graph(path)
    
    print(f"\nРезультат:")
    print(f"Всего узлов (ресурсов): {G.number_of_nodes()}")
    print(f"Всего рёбер (зависимостей): {G.number_of_edges()}")
    
    # Проверка инварианта ацикличности
    if nx.is_directed_acyclic_graph(G):
        print("Инвариант ацикличности: ВЫПОЛНЕН (True)")
    else:
        print("Инвариант ацикличности: НАРУШЕН (False) - обнаружены циклы!")

if __name__ == '__main__':
    main()