# Prospector BR (Python)

## Rodar no seu computador
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export GOOGLE_API_KEY=sua_chave APP_PASSWORD=sua_senha   # Windows: set
python app.py        # abra http://localhost:5000
```

## Publicar (GitHub + Vercel)
1. Suba a pasta para um repositório no GitHub.
2. Importe na Vercel (ela detecta o Flask em `app.py`).
3. Em Environment Variables, crie `GOOGLE_API_KEY`, `APP_PASSWORD` e, se quiser a busca web, `SERPAPI_KEY`.

## Chaves
- Google: Cloud Console → ative **Places API (New)** → crie uma chave e restrinja a essa API.
- SerpAPI (opcional): serpapi.com, tem plano gratuito limitado.

## Uso responsável (LGPD)
Use dados públicos de empresas, ofereça descadastro e respeite pedidos de remoção.
