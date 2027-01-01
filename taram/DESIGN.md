# Why taram is built like this

The README says what it does. This is about the decisions, and what was thrown away.

## Value moves only inside letters

Every holder of value is an undead actor of strigoi with a small state: `p.NAME` (wallet), `m.GOOD` (order book), `a.GOOD` (auctions), `w.ID` (wager), `b.NAME` (budget), and `treasury`. A wallet that pays takes the coins out of its state and puts them into the letter, and strigoi writes both in one go. So there is no moment in which something is in two places or in none, and no transaction over two accounts is needed.

- A letter from outside has an id, and an actor takes each id once. Ids belong to the recipient, so all commands of a player go through the player's own wallet, also those for a market or a wager. They begin with `c:` if a player chose them, `g:` for gifts and `k:` for charges, so nobody can use up the ids of somebody else.
- **No letter may ever fail.** strigoi keeps a letter that fails, and the actor would be stuck with it for good. So whatever does not fit is refused, and the value goes back with the refusal.
- The wallet keeps 64 receipts. A command that comes again is answered from there. Without that, a repeat would hear "done" for something that was refused.
- The audit adds up all actors. It is exact between two commands, because the bank delivers everything that comes of a command before it takes the next.
- What does not exist never gets a letter, because that would make an actor for it.

strigoi's own loop, `vigil`, looks at every actor after each letter, and nothing else can come in meanwhile. The bank has its own loop, which wakes only those who got a letter.

## Many commands, one flush

Waiting for the disk takes longer than most commands. So the bank does whatever waits in one round, puts it on disk together, and answers after that.

- **Nobody waits for company.** A round takes what is there, up to 32 commands, and nobody new joins after 50 ms. A command that comes alone is done alone, as fast as before.
- **No answer before the flush.** `round` returns the answers only when everything is on disk, so the loop has nothing to send before. Until then only the bank itself sees what it did, and a sudden end takes back what nobody has heard of.
- **A backup waits for the end of its round.** What was done in the middle may not be in the folder yet.
- **The bank beats after each command**, and not once for each round. Paying out a large wager takes a while, and a round may have several. It also beats before each letter of news, because a slow stream may take a second for one. If a thread of it hangs it does none of this, however busy it is, or nobody would ever replace it.
- The news get 8 letters for each command, as before, or a busy bank would leave them further and further behind.

## Coins are finite, goods are not

All coins are in the treasury at the start. Welcome and rewards come out of it, fees and the rake go back. An empty treasury pays nothing. Goods come into the world by gathering, recipes and gifts, and go out of it by recipes and charges, and the wallets count both.

An open offer has its value in the book. That costs a player some freedom, and in return no trade can fail for want of money.

Bets are a pool. Fixed odds would need somebody who takes the risk, and a bank that can go broke. Betting is closed by the clock of the bank, not by the program that runs the event, and a result before that is refused. The first result counts.

## Work that takes time

What a recipe takes stays in the wallet until the goods are ready, in a list of its own, and only then the fee goes to the treasury. So whoever takes something back gets all of it, like an offer from the book, and the treasury never has to give anything back, which it could not if it were empty. All that a finished work changed is told in one fact.

- Before 0.18.0 the goods were in a letter that the wallet had sent to itself for later. Nobody can take a letter back, and nobody could see what was in it.
- **A wallet has one letter to itself, for what is ready first**, and not one for each work. With one for each, a script that starts something long and stops it again would leave a letter on the disk each time, for up to a week. A new one goes out only if it comes before all others.
- Stopping costs nothing. A game that wants to keep the fee would need a rule for it, and no game has asked. Meanwhile one of 8 benches is taken, which is what a long work costs besides.
- Nobody is told when something is ready but the programs that read the news. A player asks `/me`.

## The news

A program that is told of a sale after the bank has written it down can miss it: the bank may die in between. One that is told before may hear of something that never happened. So a fact is a letter to the actor `news`, in the same write as the change. That actor publishes, waits until the stream has it, and only then is the letter over. If it dies in between, the same letter goes out again with the same numbers.

- The facts of one change share one letter, because each letter is a write of its own.
- News goes out after the answer, a few letters at a time. If the stream does not take it, the bank tries again after 5 seconds and serves everybody meanwhile.
- **It costs throughput**, see the README. Cheaper ways were a stream that may lose something, or numbers for each actor instead of one row for all. The first would have made every quest program ask the bank again, and the second would have made it hard to see that something is missing.
- The stream's own check for doubles covers two minutes. That is why the number is in the message.

## A backup

The program that writes to a folder copies it, between two pieces of work, and the bank between two rounds. So no snapshot of the store is needed: the copy is what a sudden death at that moment would leave, and the storm shows that a bank gets up again from that. `kv` writes tables and blobs once and aside, so they are linked, and only the log, the manifest and strigoi's mark are copied. Link the log too, and the copy goes on changing: a test fails then.

The bank comes last. What quests, contests or prices know and the bank does not would never have happened, and they would take the next facts with these numbers for old and leave them out. The other way round they only miss a moment.

This rests on how `kv` 0.0.30 writes its files. A new Blood has to pass that test before anybody trusts a backup.

## Payments, and the welcome

Whoever comes gets coins, and nobody can tell whether a name is a person. With payments, a script could have come under a thousand names and sent all of it to one. So the welcome is for spending.

The first idea was to mark those coins and to spend them first. But then an order over all of them, taken back, returns coins without a mark, and so does the stake of a wager without a winner. Every way back would have to know the mark. Instead **a payment has to leave as many coins in the wallet as the welcome had**, wherever those went meanwhile. So nobody can ever pay more than what they got besides the welcome, and orders and wagers need to know nothing. The price is that somebody who has spent their welcome honestly has to earn as much again before they can give anything away.

- A wallet from before 0.14.0 does not know what it got. For those it is what the game gives now.
- It closes the direct way and not every way: goods at a silly price move coins, too. Closing that would take a limit on prices, and that is no market any more.
- Who was paid gets no receipt but an entry in a short list of its own. A wallet has 64 receipts, and somebody could have pushed them out with 64 payments of one coin.
- The bank looks whether there is somebody with that name before it writes a letter. Names never go away, so no payment has to come back.

## Budgets

`Fund` names the total and not what to add. Ids are forgotten after a week, and whoever funds a program at every start would else give it more each week. For the same reason `taram grant` gives the merchant its first goods only if its wallet has never done anything, and the id of its present has the week of the sale in it.

A reward that a budget cannot pay is refused before there is a letter, so the same id works once there is more in it. It is never paid in part.

## The merchant's price

It pays what a thing will be worth to it when a whole lot more is on the shelf, and asks what it was worth with a whole lot less, and a coin on top. So its own price never moves past what somebody has just paid, and going back and forth cannot earn anything. A plain spread around a price that moves does not have this property: whoever sells enough to push the price down buys back for less.

It takes its offers back and makes new ones after each sale. What it has is in its wallet and what it offers in its receipts, so it keeps nothing, and a new life takes over the offers of the last.

## Quests

They are a program next to the bank and not a part of it. The bank has to write everything down one by one, so whatever is not about value should not be in its way. Without the quests everybody plays on, and later they catch up.

Each player has a diary, an actor in a crypt of its own. The letter with a fact has its number, and a diary ignores what is not newer than the last. That is only right if facts come in order. A NATS consumer with several facts on their way does not promise it: after a crash the unconfirmed ones come again after newer ones. So there is one on its way at a time, and it is confirmed when it is on disk. Nobody has to write down how far the program has read, and when the consumer is lost it can begin from the start.

The end of a quest and the debt are one write. Then the bank is asked until it says yes, with an id made of quest and round, and only then the debt is crossed out. Whoever dies in between asks again, and the bank knows the id for a week.

Rounds go by the time in the fact and not by the clock when it is read, or a program that catches up would count yesterday's berries for today.

## Contests

Another program next to the bank. A wager with a program as its judge would have needed somebody to open it, bets, and a list of who takes part. Here everybody takes part by playing.

- **The end is a fact and no moment.** When the clock says six, the bank may be dead with a sale in its journal that nobody has heard of. The numbers of the news have no gap, so the first fact from after six proves that everything before it was heard. The program therefore listens to all facts, also to those that count for nothing. In a realm where nothing happens nobody wins, until something does.
- **A gap makes the round void.** Whoever is missing in the news cannot be told, so paying anybody could be wrong. For a quest a gap only costs some progress, but here it would give the prize to somebody else.
- **Sales count net, and a debt stays.** Goods pass from player to player only by sales, on the market or in an auction. So what a group of friends sells among itself adds up to nothing, in one round and over many. A limit for each pair, or a list of suspects, would have to guess.
- **One file, and no journal.** Like the prices it writes its state whole, at most once a second, with the number of the last fact in it. Winners and debts are in the same write, and a prize is only asked for when that is on disk. So another life reads the same facts, finds the same winners and asks with the same ids.
- **Its consumer has a fixed name** and is made anew in each life, because it has to begin where the file ends. A name for each life, as the prices have, would need an account that may delete everybody's consumers.

## The price history

It is a program of its own for the same reason as the quests: the bank should not write down what is not about value.

Unlike a diary it is no actor on disk. Everything in it can be made again from the news, so a journal would only pay twice for that. It keeps the bars in memory, and once a second it writes whole files: first each good that has changed, with the number of the last fact in it, and then a bookmark with how far it has read. A new life reads on from a minute before the bookmark, and each good leaves out what it has already. So it may die anywhere between two files.

- **Its place is on its own disk and not with the server.** A consumer that remembers would have to be told only after each write. Here each life has a consumer of its own, which the server forgets, and a fact is confirmed at once. There is still only one on its way at a time, or the first and the last price of a bar could change places after a reconnect.
- When the stream is gone, it writes before it ends. The first version did not, and the check with a deleted stream found it: a second of sales was gone for good.
- An old number with a new time can only come from another bank. Without that check it would take everything from a new bank for repeats, and stand still without a word.
- **The book is in the same program**, because it needs the same things: all facts once and in order, whole files, a bookmark. It is one more file, written before the bookmark, with the number of the last fact in it. If that file is not there, all news is read again, and the bars leave out what they have.
- For the book the news had to say more: what a welcome was, what a recipe took, and what the treasury kept of a wager. The last two are in facts that were there already, because each new letter would cost the bank a write. So what a recipe takes is told when its goods are ready and not when it begins.
- The book can say what it has missed, because it hears all facts and their numbers have no gap. A book that could be wrong without a word would be worth little.
- What is kept is counted in bars and not in time. So a clock that jumps ahead pushes out one bar, and not a whole year.

## The map

One actor for each region. It alone moves who is in it, so there are no locks between players, only one at the border. `atlas.blood` has the book of who is where, and a copy of each region from its last tick, from which a crashed actor starts again. A body changes hands in the atlas in one step, and the neighbour takes it in with its next tick. The first plan sent it by mailbox, where it could be lost in a crash or doubled by an old copy.

A region is told how much time went by, and never asks a clock. After a pause nobody jumps.

What is gathered goes into a JetStream stream before the player hears "yes", and the bank confirms it only when it is on disk. If the world dies in between, the player sends the same id again, and the bank takes it once.

## Who comes and who goes

The facts of the bank are never lost, because each is written with its change. The world writes its map every 2 seconds and nothing else, so it cannot promise that. A disk for every step would cost far more than the thing is worth.

What it can promise is that the last word is right. It compares who is where with what it has said, and says the difference. When a word may be lost, it cannot know whether the listener has it, and no later difference would put that right. So then it says `Began` and everything from the start. A new life does the same, and does not even have to remember what the last one said.

One loop looks at the book of all regions, and not each region for itself: a dragon at a border notices players on both sides. That takes less than half a millisecond with 256 places and 2000 players, measured once by hand in a release build.

## Who is who

A key is a name with an HMAC of it, so the gate refuses made-up ones without asking anybody. That a name belongs to somebody is decided by the bank, in the wallet: the first claim counts. The bank sees only an HMAC of the claim. Without a claim, a second `join` would hand out somebody else's key, and refusing it would lock out whoever lost the first answer.

**Keys have numbers.** The number is in the key and under the HMAC, and the wallet says which one is good. To end a key is to add one.

- *No digests of keys in the bank.* With a number there is nothing to steal there, and a lost answer can be given again, because the gate makes the same key once more. A key made of dice would be gone.
- *It takes the claim.* If the key were enough, a thief could be faster and lock the owner out.
- *A request names the key that shall end.* So one that comes twice, or late, ends no key of today.
- *The bank looks at the number in the same moment in which it does something.* So no money moves with an old key, however many gates there are.
- *Walking never comes to the bank.* For that the gate asks, and believes the answer for 2 seconds. While the bank is away it goes by what it heard last, because then nobody can end a key either, and players should be able to go on walking. Whoever it has never heard of has to wait.
- *Each key has its own tries.* A thief with an old key would else use up those of the owner.

Players and programs speak to the bank in the same words, and only some of them are for players. The gate builds those itself, field by field, so nothing that a player sends can become one of the others.

## What a program may

NATS knows accounts, and can only decide by subject. So the subject says what is asked and about whom, and it is computed from the request, in `rights.blood`. The bank computes it once more and refuses what does not fit. Without that, the merchant could say "fund me" under the subject for its own commands.

- **No list of rights in the bank.** It would need to know who asks, and NATS does not tell it. A signature in each request would, and that is what accounts are for already.
- **Nobody fills their own budget.** Merchant and quests did that at their start before, out of a file on their own disk, so the budget was only a promise. Now the owner does it, and they wait.
- Coins and goods have different subjects, because a budget holds back only coins. The merchant needs no goods after its first ones.
- Wagers and things belong to whoever may use the part of their name before the first `-`. A subject cannot be allowed by the beginning of a word, and a program needs many of both.
- vircolac has one place for all answers, `_INBOX`, so programs can read those of others. They are about what players and markets have, and never about claims or keys.

## The gate's limit is fixed

A kitchen that was tried on these libraries found no gain in a limit that follows latency ([ADR 0013](../docs/adr/0013-what-the-kitchen-taught.md), one run each). Here nobody tried, so it is the simpler one. Places are kept for money, because a player who cannot walk waits, and one whose bet does not come through before the close is wronged.

## Auctions

For a thing that has no price yet, and the first feature for which coins have to be set aside until somebody else answers. That needed no new way to hold anything: the house has the goods and the best bid in its state, as a market has an offer.

- **One house for each good**, `a.GOOD`, and not an actor for each auction. Actors stay for good, so players could have filled the disk with them. 100 lots fit in a house, and 3 of one player.
- **Only the best bid is held.** The letter that takes it in sends the one before it back, so nobody has coins in an auction that they have lost.
- **The welcome is not for bidding.** Whoever sells in an auction knows who will bid, if they want to. So a script could have come under a thousand names and bought a piece of wood from itself with each. A bid therefore has to leave as much in the wallet as a payment does. On the market this hole is only small, because whoever asks less sells first.
- **A late bid makes it longer**, by 10 seconds from then. Otherwise the last one to click wins, and programs click best. Each bid is 5% more, so that comes to an end.
- **One letter for each lot is on its way**, for when its time is over. If a late bid has moved that, the letter goes out once more. One for each bid would have been up to the players.
- **Contests count it as a sale.** They rest on goods going from player to player in one way only. With a second way that nobody counts, two friends could have sold on the market and handed back in an auction, and won every contest of sellers.
- The price history does not have it. What one player gave another for a heap of 50 is no price of the market.

## Places

The bank has the rules and does not know where anybody is. The world knows that and nothing of money. So the gate goes between them: it brings the command to the bank, the bank says that it belongs to a sawmill, the world says whether the player is at one, and the gate brings the command again with that. Two more questions, but only for what is tied to a place. Asking the world first would have been simpler, and nobody could have traded anywhere without it.

The bank looks for the receipt before the place, or somebody who asks again after walking on would hear a no for what was done. It looks at the place before it writes a letter, so a no for the way leaves the id free.

## A wager is paid with one letter for each player

It was one for each bet, up to 10,000 of them. Measured, 3000 took more than a second, so a full wager would have come close to the 5 seconds after which the father takes a bank for dead.

## What a second opinion changed

The design was reviewed before anything was written, and the code once it worked. From the first review came: no letter may fail; receipts; an own loop instead of `vigil`; the claim, without which `join` was a way to take over accounts; ids that say where they come from; the clock that closes betting; and that nobody trades with themselves. An actor that counted all goods was dropped, because every command would have had to pass through it.

The second one looked at the finished code and attacked it. It found no way to make, steal or double anything, and these ways to stop the realm, all closed since and most of them tested: whoever connected to MQTT with the bank's name threw it out there, and its father then killed it for a silent thread; one player could fill the disk with commands that cost nothing; a book full of worthless offers froze its market, because an offer needed a place before it could trade; two false `join`s a second kept everybody else out; and the world said yes to moving a thing that was just crossing a border, and then did not.
