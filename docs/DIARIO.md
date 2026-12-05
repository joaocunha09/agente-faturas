# Diário do projeto

Uma entrada por sprint: o que foi feito, o que aprendi, o que mudou no plano.

---

## Sprint 1: fundações e dados de teste (23 nov–5 dez 2026)

**Feito:** as 9 tarefas (S1.1 a S1.9) e ainda a S2.2, adiantada na S1.9. As regras fiscais estão em código e testadas: modelos, NIF, parser do QR, taxas de IVA com vigência e validações com 14 códigos de alerta. Há um gerador de 40 faturas sintéticas reprodutíveis (PDF, fotografias e gabarito) e um leitor de QR em PDF e imagens. 287 testes e 36 decisões registadas.

**Aprendi:**
- Um teste só protege o que verifica. Um `set` no lugar de um tuplo passou 105 testes (S1.5), e o nível de correção do QR também passava sem ninguém dar por isso (S1.8). Estragar o código de propósito (*mutation testing*) mostrou o que faltava testar.
- Medir antes de implementar: a receita de pré-processamento do plano não lia nenhum dos casos difíceis, e escolhi outra a partir de medições (S1.9).
- Verificar antes do commit: um terço dos commits do sprint foram correções, e o lint chegou à revisão por limpar. Daí o hook de pre-commit (D-034).

**Mudou no plano:**
- O sprint acabou 6 dias depois do previsto: a estimativa era de cerca de 12 h, e a S1.8 precisou de duas partes. Os sprints seguintes foram empurrados uma semana, sem mudar a ordem; reavaliar no fim do Sprint 3.
- Decisões que se afastaram do plano: os períodos de IVA só têm `desde` (D-017); o formato do ficheiro vê-se pelo conteúdo (D-032); o pré-processamento do QR foi escolhido com dados (D-033).
- Um código de alerta novo, `IVA_NAO_VERIFICADO` (D-022).
- Ferramentas: um hook de pre-commit (D-034), a marca `lento` nos testes que geram ficheiros, e a `qrcode` passou a dependência de desenvolvimento.
- Os ramos dos sprints apagam-se depois do merge, porque a tag tem o mesmo nome (D-035).
- Saiu do plano uma secção que não pertencia ao projeto, também dos commits antigos (D-036).
