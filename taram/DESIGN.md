# Why taram is built like this

The README says what it does. This is about the decisions, and what was thrown away.

## Value moves only inside letters

Every holder of value is an undead actor of strigoi with a small state: `p.NAME` (wallet), `m.GOOD` (order book), `w.ID` (wager), and `treasury`. A wallet that pays takes the coins out of its state and puts them into the letter, and strigoi writes both in one go. So there is no moment in which something is in two places or in none, and no transaction over two accounts is needed.

- A letter from outside has an id, and an actor takes each id once. Ids belong to the recipient, so all commands of a player go through the player's own wallet, also those for a market or a wager. They begin with `c:` if a player chose them, `g:` for gifts and `k:` for charges, so nobody can use up the ids of somebody else.
- **No letter may ever fail.** strigoi keeps a letter that fails, and the actor would be stuck with it for good. So whatever does not fit is refused, and the value goes back with the refusal.
- The wallet keeps 64 receipts. A command that comes again is answered from there. Without that, a repeat would hear "done" for something that was refused.
- The audit adds up all actors. It is exact between two commands, because the bank delivers everything that comes of a command before it takes the next.
- What does not exist never gets a letter, because that would make an actor for it.

strigoi's own loop, `vigil`, looks at every actor after each letter, and nothing else can come in meanwhile. The bank has its own loop, which wakes only those who got a letter.

## Coins are finite, goods are not

All coins are in the treasury at the start. Welcome and rewards come out of it, fees and the rake go back. An empty treasury pays nothing. Goods come into the world by gathering, recipes and gifts, and go out of it by recipes and charges, and the wallets count both.

An open offer has its value in the book. That costs a player some freedom, and in return no trade can fail for want of money.

Bets are a pool. Fixed odds would need somebody who takes the risk, and a bank that can go broke. Betting is closed by the clock of the bank, not by the program that runs the event, and a result before that is refused. The first result counts.

## The map

One actor for each region. It alone moves who is in it, so there are no locks between players, only one at the border. `atlas.blood` has the book of who is where, and a copy of each region from its last tick, from which a crashed actor starts again. A body changes hands in the atlas in one step, and the neighbour takes it in with its next tick. The first plan sent it by mailbox, where it could be lost in a crash or doubled by an old copy.

A region is told how much time went by, and never asks a clock. After a pause nobody jumps.

What is gathered goes into a JetStream stream before the player hears "yes", and the bank confirms it only when it is on disk. If the world dies in between, the player sends the same id again, and the bank takes it once.

## Who is who

A key is a name with an HMAC of it, so the gate looks nothing up and any number of gates could run. That a name belongs to somebody is decided by the bank, in the wallet: the first claim counts. The bank sees only an HMAC of the claim. Without a claim, a second `join` would hand out somebody else's key, and refusing it would lock out whoever lost the first answer.

Players and programs speak to the bank in the same words, and only some of them are for players. The gate builds those itself, field by field, so nothing that a player sends can become one of the others.

## The gate's limit is fixed

usturoi found no gain in a limit that follows latency. Here nobody tried, so it is the simpler one. Places are kept for money, because a player who cannot walk waits, and one whose bet does not come through before the close is wronged.

## What a second opinion changed

The design was reviewed before anything was written, and the code once it worked. From the first review came: no letter may fail; receipts; an own loop instead of `vigil`; the claim, without which `join` was a way to take over accounts; ids that say where they come from; the clock that closes betting; and that nobody trades with themselves. An actor that counted all goods was dropped, because every command would have had to pass through it.

The second one looked at the finished code and attacked it. It found no way to make, steal or double anything, and these ways to stop the realm, all closed since and most of them tested: whoever connected to MQTT with the bank's name threw it out there, and its father then killed it for a silent thread; one player could fill the disk with commands that cost nothing; a book full of worthless offers froze its market, because an offer needed a place before it could trade; two false `join`s a second kept everybody else out; and the world said yes to moving a thing that was just crossing a border, and then did not.
