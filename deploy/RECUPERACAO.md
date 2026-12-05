# Recuperação de emergência

Este guia é para quando o Kevin não puder ajudar e o servidor da Peludinhos tiver parado ou sumido. Entregue-o, junto com o kit de recuperação, a uma pessoa de TI de confiança. Use-o só em emergência.

## O kit de recuperação

A administradora recebeu do Kevin, por um link do Bitwarden Send, um texto com:

- **master.key**: a chave que decifra os CPFs. Sem ela, os CPFs guardados se perdem.
- **restic password**: a senha que abre os backups. Sem ela, os backups não servem para nada.
- **Chave B2 somente leitura** (keyID e applicationKey) do bucket `NOME_DO_BUCKET` no Backblaze B2 (endpoint `ENDPOINT_DO_BUCKET`). Ela lê os backups, mas não consegue apagar nada.

Guarde o kit num gerenciador de senhas ou impresso em lugar seguro, com o mesmo cuidado de uma senha de banco. Com ele, qualquer pessoa lê os CPFs e endereços dos adotantes. Nunca o envie por WhatsApp ou e-mail.

## O que existe nos backups

Todo dia de madrugada, o servidor envia ao B2 uma cópia criptografada do banco de dados e das fotos (públicas e privadas). As cópias ficam por 30 dias. No bucket há dois repositórios [restic](https://restic.net):

- `nightly/`: banco e fotos;
- `erasures/`: a lista de pessoas que pediram para ser apagadas (LGPD). Ela é reaplicada depois da restauração, para que essas pessoas não voltem.

## Como restaurar (para a pessoa de TI)

O código está no GitHub em `kevnoli/peludinhos` (repositório privado; a administradora precisa ter acesso ou uma cópia). O passo a passo completo está em [deploy/README.md](README.md). O resumo:

1. Prepare um servidor Linux com Docker Compose v2, Bash, `flock`, `rsync` e `restic` 0.18 ou mais novo. Clone o repositório.
2. **Baixe o bucket inteiro para o disco local.** A chave do kit é somente leitura, e o restic não restaura direto do B2 com ela, porque precisa gravar um arquivo de trava. Por exemplo, com o [rclone](https://rclone.org), criando um remote `b2kit` do tipo `b2` com o keyID e a applicationKey do kit:

   ```sh
   rclone copy b2kit:NOME_DO_BUCKET /srv/peludinhos-backup-copia
   ```

3. Crie a pasta de segredos (por exemplo `/srv/peludinhos-secrets`, permissão `0700`, dono UID 10001) e grave nela:
   - `master.key` com a chave do kit;
   - `restic-password` com a senha do kit;
   - `restic-admin.env`, apontando para a cópia local:

     ```sh
     RESTIC_REPOSITORY=/srv/peludinhos-backup-copia/nightly
     RESTIC_ERASURE_REPOSITORY=/srv/peludinhos-backup-copia/erasures
     RESTIC_PASSWORD_FILE=/srv/peludinhos-secrets/restic-password
     ```

4. Crie o `.env` na raiz do checkout como em [deploy/README.md](README.md), com `PELUDINHOS_SECRET_DIR=/srv/peludinhos-secrets`, `PELUDINHOS_RESTIC_ENV_FILE=/srv/peludinhos-secrets/restic-admin.env`, uma senha nova de banco e o endereço público onde o app vai ficar em `PELUDINHOS_PUBLIC_BASE_URL`.
5. Construa as imagens e restaure:

   ```sh
   docker compose build api web
   bash deploy/ops.sh restore
   docker compose up -d
   ```

   O comando carrega o banco e as fotos, reaplica as exclusões, encerra as sessões antigas e arruma as fotos. A administradora entra com o mesmo e-mail e senha de antes.
6. Aponte o domínio para o novo servidor, com HTTPS (por exemplo um proxy com Let's Encrypt na frente da porta publicada pelo Compose).

Tudo o que foi feito depois do último backup noturno se perde. A administradora deve conferir o que mudou desde a data do backup, que aparece na saída da restauração.
