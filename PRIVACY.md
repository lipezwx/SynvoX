# Privacy

[Em português](#privacidade)

Synvox keeps your finances on your computer. It has no account, no analytics and no ads.

**On your computer:** your bills, income, balance and settings are saved in the app's data folder
(`%LOCALAPPDATA%\Synvox\InvoiceExtractor` on Windows, `~/Library/Application Support/Synvox/InvoiceExtractor` on
macOS, `~/.local/share/Synvox/InvoiceExtractor` on Linux). The local reader and its OCR work offline.

**Something leaves your computer only if you turn on *Read documents with AI* with an online provider:**

| What | When | Sent to |
| --- | --- | --- |
| Up to three pages of the PDF, as pictures, and its text | When you scan a document | The provider you picked in Settings (NVIDIA, OpenRouter or your own server) |
| Totals and categories, without names, notes or documents | Once a day, for *Today's suggestion* | The same provider |

That provider's own privacy policy applies to what it receives. With Ollama, the model runs on your computer and nothing
is sent. Your provider key is saved in `ai_settings.json`, in the data folder.

**To delete everything,** remove the data folder. On Windows, the uninstaller offers to do it.

Questions: [open an issue](https://github.com/lipezwx/SynvoX/issues), without attaching real invoices.

---

# Privacidade

O Synvox guarda suas finanças no seu computador. Não tem conta, não coleta dados de uso e não mostra anúncios.

**No seu computador:** contas, receitas, saldo e configurações ficam na pasta de dados do app
(`%LOCALAPPDATA%\Synvox\InvoiceExtractor` no Windows, `~/Library/Application Support/Synvox/InvoiceExtractor` no macOS,
`~/.local/share/Synvox/InvoiceExtractor` no Linux). O leitor local e o OCR funcionam offline.

**Algo só sai do computador se você ligar *Ler documentos com IA* com um provedor online:**

| O quê | Quando | Para quem |
| --- | --- | --- |
| Até três páginas do PDF, como imagem, e o texto dele | Quando você lê um documento | O provedor que você escolheu em Configurações (NVIDIA, OpenRouter ou o seu próprio servidor) |
| Totais e categorias, sem nomes, observações ou documentos | Uma vez por dia, para a *Sugestão de hoje* | O mesmo provedor |

O que o provedor recebe segue a política de privacidade dele. Com o Ollama, o modelo roda no seu computador e nada é
enviado. A chave do provedor fica salva em `ai_settings.json`, na pasta de dados.

**Para apagar tudo,** exclua a pasta de dados. No Windows, o desinstalador oferece essa opção.

Dúvidas: [abra uma issue](https://github.com/lipezwx/SynvoX/issues), sem anexar notas reais.
