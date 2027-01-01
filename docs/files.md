# Files your agents make

When your agent makes something, a deck, a report or a spreadsheet, you can open it from
wherever you read about it.

## Documents, decks and spreadsheets

Ask for the thing you need, in your own words:

- "Write a proposal for a cafe website, ₹1,80,000, six weeks. Make it a Word document."
- "Make a deck to pitch my notebook box to a shop owner."
- "Make a wedding budget in Excel, 150 guests, 8 lakh."
- "Invoice Paper & Co for 3 days of design at 12,000 rupees a day, plus 18% GST. I'm Asha Rao Design." An invoice in rupees
  with GST comes out as a tax invoice, and what only you know (GSTINs, the number) is marked in yellow for you to fill.
- "Design a menu for my bakery that I can print and put on the counter."
- "Invoice Marigold Cafe for 20 notebooks at ₹450, plus 18% GST, as a PDF."

Bento makes the file itself, so it works the same on any machine and with any AI. The first
pages show under the answer.

![A pitch deck under an answer in Chat: the first slides, with Open and Download](screenshots/outputs-chat.png)

**Open** shows all the pages, without leaving Bento. From there you can download the file, open
it in its own app at the machine, or tap **Ask for a change** and say what you want different.

![A proposal open in Bento: its title, the price and what the client gets, with Ask for a change, Open in its app and Download](screenshots/outputs-open.png)

On a phone it fills the screen, and a page's words stay a readable size.

![A deck, a proposal, a budget and a flyer, each open on a phone](screenshots/outputs-phone.png)

**A flyer, a poster, a menu or an invitation** is drawn for you, as a PDF to print and a picture
to send:

![A yard sale flyer and a bakery menu, each made from one sentence](screenshots/outputs-page.png)

A few things to know:

- **Blanks are marked.** What you didn't say, your phone number or a bank account, is highlighted
  in the file and listed in the reply.
- **Sums are worked out by Bento.** Invoice totals and spreadsheet formulas are checked when the
  file is made. In a spreadsheet the coloured cells are the ones to change.
- **Looks.** Say which you like: *studio*, *paper*, *forest*, *ocean*, *sun*, *mono* or *night*.
  Give your brand's colour and it's used, darkened where words need it to be readable.
- **PDF needs a browser on the machine.** Bento brings its own. Without one it says so and makes the
  Word, PowerPoint or Excel file.
- **Your edits are safe.** A change replaces the version Bento made. If you have edited the file
  yourself, the new version is saved beside it.

They're saved in `documents` in your workspace. A story on the [Stage](stage.md) saves as a deck, a
document or a PDF the same way.

Your agents can also read Word documents, spreadsheets and decks you put in their folder. They get the words and
the numbers in them.

## In chat

A reply that names a file gets a card for it underneath, with **Open** and **Download**. The
name in the reply becomes a link too.

![A reply naming a deck, with a card for the deck and one for a notes file, each with Open and Download](screenshots/chat-file-chips.png)

*Open* does what makes sense where you are. At the machine itself, it opens the file in the
app that owns it (Keynote or PowerPoint for a deck, Preview for a PDF). From a phone or
another computer, opening it on the machine would start an app in another room, so it shows
the file in your browser when a browser can show it, and downloads it when it can't.

A video or a sound plays right in Bento, wherever you are, with *Open in another app* and
*Download* above it. Press Esc or tap outside it to close it.

![A demo clip playing in Bento's own player over the chat, with Open in another app, Download and close](screenshots/chat-video-player.png)

The same cards appear in the agent panel of every app and in the prompt bar's answer.

## On your phone

On Telegram and WhatsApp, the files a reply names arrive right after the reply, as
documents. Telegram lets a bot send files up to 50 MB and WhatsApp up to 100 MB (16 MB
through a linked phone). A bigger file is named instead, with where it is on the machine.
To stop it, set `telegram.files` or `whatsapp.files` to `false`.

## In the Office

Your agent's office has a filing cabinet. When an agent saves a file, a paper flies into it
and a red badge counts what's new. Tap the cabinet, or **Files** in the Office's bar, to see
everything your agents made, newest first, each with Open and Download.

![The Office with the filing cabinet open: a list of files, newest first, each with Open and Download](screenshots/office-files.png)

## From a terminal

```
bento files            # the 20 newest, with size, age and full path
bento files --limit 50
```

`bento make` makes one without the chat, with the server up or down:

```
bento make document notes.md --theme paper --pdf   # Word and PDF from a markdown file
bento make deck pitch.json                         # {"title": …, "slides": [{"kind": "points", …}]}
bento make sheet budget.json                       # {"title": …, "sheets": […]}
bento make show documents/pitch.pptx               # what a file was made from, to change and make again
```

## The Files app and the Gallery

**Files** opens on what was made or changed lately. Each card shows what's inside: the picture, the first page of a
document Bento made, or the first lines of a text. Your folders are under it, and the search finds a file by its name or by
what's in it, a Word document Bento made included.

![Files: the latest files, each showing what is inside it, with the folders below](screenshots/files-lately.png)

**Gallery** is a wall of the pictures, videos and sounds your agent made or you added. Tap one to see it large, what was
asked for, and to open or delete it.

## Tidy a folder

"My Downloads folder is a mess. Tidy it up." Bento looks at the names, works out folders, and shows you the whole sort
before it moves anything. Exact copies go to a folder of their own.

- **Nothing is deleted, renamed or overwritten.** A name that's taken gets a number.
- **"Undo" puts everything back** where it was.
- It only touches files lying loose in that folder. A folder with a Git repository in it is left alone.

A folder outside Bento's workspace needs your yes once. The card says what your agent may do there and until when. It's
shared with you, not with the other accounts on this computer, unless you say so. Take it back in the Users app, or just
say so.

![The card for tidying Downloads: which files go to which folder, that nothing is deleted or overwritten, and Allow once](screenshots/success-tidy-desk.png)

<img src="screenshots/success-tidy-phone.png" alt="The answer on a 390px phone: what went where, what is left to decide, and that undo puts it back" width="300">

## Scripts your agents keep

When an agent will run the same calculation again, it saves it as a file instead of writing it fresh each time: a name, a heading,
one line on what it's for, and the values that change as inputs. They're in `scripts/<heading>/` in your workspace, and **Files**
shows them with what each needs and whether you've said yes.

![Scripts in Files: each under its heading, with what it does, when it ran and whether you approved it](screenshots/files-scripts.png)

- **You say yes to the script, once.** The card shows the code, its inputs and what it reads as doing. After that any of your agents and
  missions may run it, with other inputs, without a question.
- **Your yes is for exactly that text.** When anything in the file changes, whoever changed it, you're asked again and the card shows
  what's different.
- A script that deletes, installs, starts other programs or touches keys is approved only for the inputs on the card, because another
  value could do something else.
- Every agent is told which scripts there are, so it uses one instead of writing it again. Sending the same code with other numbers is
  turned back with a request to save it.
- What a script does is read from its text. It's a reading, not a check, so read a script you don't know.

Press one to read it, approve it, take your yes back or remove it. The yes is also in **Permissions**, with everything else you said yes to. In a terminal:

```
bento scripts                     # every script, under its heading
bento scripts show price-test     # its text, and what changed since you approved it
bento scripts approve price-test  # or take-back, remove
```

## Where files live

Everything your agents make goes in **your workspace**, the folder the Files app shows. That
includes turns answered by Claude Code, Antigravity CLI or Codex. Until 0.6.5 those went to the
machine's shared folder (`~/.agentos/workspace`) instead, so on a machine with accounts a
deck could be made and still be missing from Files. If a folder is set in
Settings → Executors, forwarded turns use that folder.

Only files in folders you can reach are offered. That's your own workspace, the folders an
admin shared with you (Users → Shared folders), and on a machine without accounts, or for an
admin, also the machine's shared folder and the Executors folder. A reply that names a file
anywhere else leaves it as plain text.

The Files app shows the shared folders too: when something is shared with you, a picker
beside the path switches between the workspace and each shared folder, and a read-only one
says so.

![The Files app in a read-only shared folder](screenshots/files-shared.png)
