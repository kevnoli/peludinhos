# Agent instructions

## This repo is public; private material goes to peludinhos-ops

This code repo (`kevnoli/peludinhos`) is meant to be public. Its sibling `../peludinhos-ops` (private repo `kevnoli/peludinhos-ops`) holds everything that must not be published:

- `spec.md`: the app spec, with the group's internal decisions. `docs/spec.md` here is a git-ignored symlink to it; read it freely, but commit spec changes in `../peludinhos-ops`, never here.
- `homelab.md`: the real installation (hosts, container ids, IPs, paths, schedules, backup bucket and key names).

Before committing here, check that the change contains none of the following. If it does, put that part in `../peludinhos-ops` and use a placeholder here (`IP_DO_SERVIDOR`, `NOME_DO_BUCKET`, `peludinhos-teste.example.com`):

- LAN, VPS or home IP addresses, hostnames, Proxmox container or VM ids, host paths, tunnel or reverse-proxy topology;
- bucket names, endpoints, key names or ids, cron times of the real install;
- anything about people beyond what the app's code needs: real names, phone numbers, emails, CPFs, addresses, photos of real animals or people (test data must stay obviously fake, like `ana@example.com`);
- the group's internal decisions and conversations (they belong in the spec);
- secrets of any kind. Those go to neither repo: they live in the password manager and on the server.

This applies to commit messages too. Commits use the GitHub noreply email set in this repo's git config; don't override it with a personal address.

Public docs (`README.md`, `deploy/`) describe a generic install: "o servidor", "o proxy reverso". The concrete values go in `../peludinhos-ops/homelab.md`, which you should keep up to date when the real installation changes.
