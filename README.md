<img src="web/src/assets/logo.png" width="72" height="72" alt="">

# Peludinhos | Causa Animal

Webapp para a **Peludinhos | Causa Animal** (@peludinhos.causaanimal): o **animal** vira o registro central — status, linha do tempo, vaquinhas e prestação de contas — em vez de ficar perdido no canal do WhatsApp.

> **Status: mockup só de frontend.** Não há API ainda; os dados vêm de fixtures locais em memória.

## Rodando

Requer Node 22+ e [pnpm](https://pnpm.io) 10. O toolchain é o [Vite+](https://viteplus.dev) (`vite-plus`, CLI `vp`), instalado como dependência do projeto; não precisa do `vp` global.

```bash
cd web
pnpm install && pnpm dev
```

Abra o endereço que aparecer (normalmente http://localhost:5173). O servidor escuta na rede local, então dá para abrir no celular.

| Script | O quê |
| --- | --- |
| `pnpm dev` | `vp dev`, servidor de desenvolvimento |
| `pnpm dev:https` | mesmo servidor em HTTPS (certificado autoassinado), para testar no celular: o menu de compartilhar só existe em HTTPS |
| `pnpm build` | `vue-tsc` + `vp build` (saída em `web/dist`) |
| `pnpm preview` | `vp preview` do build |
| `pnpm check` | `vp check` (Oxfmt + Oxlint) + `vue-tsc` |
| `pnpm typecheck` | só `vue-tsc` |
| `pnpm deploy:site` | build + publica em https://peludinhos-teste.example.com (ver abaixo) |

Notas sobre o toolchain:

- `web/pnpm-workspace.yaml` faz `vite` e `vitest` apontarem para as versões que vêm no `vite-plus` (Vite 8.3.8 / Vitest 5.1.1). Ao atualizar o `vite-plus`, ajuste essas versões conforme `pnpm exec vp toolchain`.
- O type checker embutido no `vp check` (tsrs) ainda não entende SFCs `.vue`, então está desligado no `vite.config.ts` e o `vue-tsc` faz a checagem de tipos.
- O TypeScript está fixado em 5.9 porque o `vue-tsc` ainda não suporta o TypeScript 7.

### Publicação

O mockup fica em **https://peludinhos-teste.example.com**: build estático servido por nginx no container Proxmox (`IP_DO_SERVIDOR`, `/var/www/peludinhos`), atrás do OpenResty (proxy, `/etc/nginx/sites-available/peludinhos.conf`, certificado Let's Encrypt via webroot com renovação automática).

`pnpm deploy:site` faz o build e envia por SSH (`root@IP_DO_PROXMOX`, via `pct exec`), trocando a pasta de uma vez. O build anterior fica em `/var/www/peludinhos.prev` para voltar rápido. `PVE_HOST`, `CT_ID` e `SKIP_BUILD=1` mudam o padrão.

### Login admin (falso)

Toque em **Entrar** e use a senha `peludinhos`. Como admin você pode:

- adicionar registros na linha do tempo (botão laranja `+` na página do animal, ou "Registro rápido" no Admin), com foto opcional redimensionada no navegador (~1600px) e mudança de status;
- lançar entradas/saídas, concluir/reabrir vaquinhas, ver os LTs (dados privados) e editar a chave Pix e o contato de adoção.

Tudo fica **só na memória**: recarregar a página volta aos dados iniciais.

## Telas

| Rota | O quê |
| --- | --- |
| `/` | Lista de animais com filtro por status (`?status=available` etc.) e busca |
| `/animais/:slug` | Detalhe: fotos, características, linha do tempo, pedidos de ajuda, gastos com o animal, Pix |
| `/animais/:slug/card` | Card "Adote o/a …" 1080×1350 gerado em canvas, com baixar/compartilhar |
| `/ajude` | Vaquinhas e pedidos (transporte, LT, ração, medicação), abertos/concluídos |
| `/prestacao-de-contas/:mes?` | Prestação de contas mensal: totais, gastos por categoria, resumo pet, lançamentos |
| `/entrar`, `/admin` | Login falso e painel admin |

## Estrutura (`web/src`)

```
types/models.ts      modelos no formato da futura API (snake_case, datas ISO, dinheiro em centavos)
services/api.ts      interface PeludinhosApi + export `api` (único ponto que as telas usam)
services/mockApi.ts  implementação em memória (regras de admin/privacidade simuladas)
mock/fixtures.ts     dados iniciais (Billi, Dalila, Lili, Nina, Flora, Matilda, Hermes, Pippo, …)
stores/              Pinia: auth (login falso) e settings (Pix/contato)
lib/                 formatação pt-BR, rótulos, resize de imagem, card de adoção, retratos placeholder
components/, views/  UI (mobile-first)
```

**Trocar para a API real:** escreva um `httpApi` que implemente `PeludinhosApi` (fetch para o FastAPI) e troque a última linha de `services/api.ts`. Os tipos já seguem o formato que o SQLModel deve devolver.

## Marca

Paleta: verde `#4F7F52`, laranja `#F28C28`, marrom `#3F2A1F`, creme `#FFF3E6`, mancha `#F8D2A8`, rosa `#E8577A`. Fontes (Google Fonts): Fredoka (títulos), Pacifico (destaques), Nunito (texto). Logo em `web/src/assets/logo.png` (256px; troque pelo original de 640px quando quiser) e favicon em `web/public/favicon.png`.

As fotos dos animais no mock são retratos cartoon gerados em canvas; nomes vêm dos posts, o resto (datas, valores, telefones, chave Pix) é inventado.
