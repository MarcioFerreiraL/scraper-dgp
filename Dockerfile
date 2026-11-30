# Imagem para o Sistema de Gestão de Pesquisa rodar a verificação periódica.
# docker run --rm -v "$PWD/saida:/app/saida" scraper-dgp   (padrão: --atualizar)
FROM mcr.microsoft.com/playwright/python:v1.64.0-noble
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY extrair_grupos_dgp.py comparar.py ./
ENTRYPOINT ["python", "extrair_grupos_dgp.py"]
CMD ["--atualizar"]
