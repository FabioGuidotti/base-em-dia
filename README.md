# Base em Dia

Mostra onde um mapa oficial de vegetação pode já não bater com a imagem de satélite. Uma pessoa confere cada mudança, e o programa gera uma versão nova do mapa sem apagar a anterior.

É um protótipo para o Desafio 2 do InovaCAR, sobre bases de referência geoespaciais. Não é um produto oficial, não foi usado por nenhum órgão e não aponta irregularidade.

## Ver o protótipo

Baixe o repositório e abra `site/index.html` no navegador. A página funciona sem internet.

## Como funciona

1. Compara imagens Sentinel-2 do mesmo período de 2025 e 2026 dentro do mapa de vegetação de 2025 do IEF-MG.
2. Separa as mudanças em três listas: **propor**, **conferir** e **queimada**.
3. A pessoa aceita ou recusa cada mudança na página.
4. `aplicar.py` gera o mapa novo só com o que foi aceito.

## Resultado medido

As regras foram ajustadas em duas áreas (A1 e A2), congeladas e medidas em outras três (B1, B2 e B3).

| Só nas áreas de teste | Base em Dia | Regra simples (queda do verde) |
|---|---:|---:|
| Alertas do INPE encontrados | 30 de 34 | 30 de 34 |
| Mudanças propostas | 23 | 159 |
| Mudanças para conferência | 134 | 0 |
| Controles marcados por engano | 0 de 9 | 0 de 9 |

Os alertas do INPE não entram na busca. Servem só para medir o acerto, cujo intervalo de 95% vai de 73% a 95%.

## Limites

- São cinco áreas de Minas Gerais, escolhidas por terem alertas. O resultado não vale para o estado inteiro.
- Nenhum especialista avaliou as propostas. Lavoura mapeada como vegetação pode aparecer como mudança.
- Mudança menor que 1 hectare não aparece. Vegetação que voltou também não.
- Não há integração com o Sicar. O mapa novo sai em GeoJSON.

## Rodar de novo

Com Python 3.11:

```sh
pip install -r requirements.txt
mkdir dados
sh baixar_todas.sh python dados
python avaliar.py dados B1 B2 B3
python comparar_simples.py dados B1 B2 B3
python exportar_site.py dados site B1 B2 B3 A2 A1
python testes.py
```

## Autoria

Fabio Guidotti dirige o projeto. Agentes de inteligência artificial escreveram o código, os testes e os textos sob essa direção.

## Licenças e fontes

O código usa a licença [MIT](LICENSE). Os dados em `site/` mantêm as condições de origem:

- Mapa de vegetação 2025: IEF-MG, IDE-Sisema, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Recortado e simplificado.
- Alertas: DETER Cerrado, INPE, TerraBrasilis, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Os dados derivados dos alertas em `site/dados.js` seguem essa licença.
- Imagens: contém dados Copernicus Sentinel modificados, 2025 e 2026.
