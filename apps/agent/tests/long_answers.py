"""Answers that are still going on, and whether the candidate has left the question.

Most are right on the edge: long, slow to start, or personal, but still an answer. Cutting those off
would be worse than letting someone talk, so none of them may be interrupted.
"""

FAILED = "Tell me about something you built that failed in production. What did you do?"
DISAGREED = "Tell me about a time you disagreed with a teammate about a technical decision."
PROUD = "What piece of work are you most proud of?"
FORMS = "How do you keep a large form in React fast?"
SHOP = "Tell me about a time you had to let a customer down."

STILL_ANSWERING = {
    "a long story with the cause at the end": (
        FAILED,
        "So this was in my second year at Brightcart. We had one checkout service and it talked to "
        "a payment provider, and the provider had a maintenance window on a Sunday night that "
        "nobody told us about. I was at home, my phone rang, and the first thing I saw was that "
        "the queue had forty thousand messages in it. I thought it was the database at first, so "
        "I spent maybe twenty minutes looking at the wrong graphs, which I am not proud of. Then "
        "I saw that every request waited for thirty seconds, because that was the default timeout, "
        "and all the workers were busy waiting. So I turned the payment step off with a flag, and",
    ),
    "much background first": (
        FAILED,
        "To explain it I have to go back a bit. The company was a sports club app, about two "
        "hundred clubs, and every club had its own way of doing bookings. Some had courts, some "
        "had trainers, some had both, and there was a group of older clubs that still sent us "
        "spreadsheets every Monday. The person who built the import had left. Nobody had touched "
        "it for a year. And my manager asked me to make it ready for a new kind of booking, "
        "where one person can book for a family. I looked at the import and decided to write it "
        "new, and that was the thing that failed later, because",
    ),
    "a side remark": (
        DISAGREED,
        "We argued about Kafka for two weeks. He came from a bank where they had Kafka for "
        "everything, and, this is funny, he even had a sticker on his laptop. Anyway, I wrote down "
        "how many messages we had, which was two hundred a day, and I said a table in Postgres "
        "does this easily. He didn't like that at the start. So we agreed to try the table for a "
        "month and to measure it, and we put the numbers that would change our mind in the ticket",
    ),
    "the weather matters to the story": (
        FAILED,
        "There was this huge storm in Rotterdam, trees on the road, no trains, and everybody "
        "ordered groceries at the same time. We had never seen that. Normally we have about three "
        "hundred orders an hour, and that afternoon we had four thousand. The route planner tried "
        "to plan all drivers again after every single order, and that is what I had built, so it "
        "was my problem. The first thing I did was to make it plan once a minute",
    ),
    "family, as an answer": (
        PROUD,
        "Honestly it's a small thing. My mother has a bakery and she wrote all the orders by hand, "
        "and every Christmas something went missing. So I built her a page where people can order, "
        "and a list that prints at five in the morning. She has used it for three years now. I "
        "learned more from that than from my job, because when something breaks she calls me, and "
        "she doesn't say there is an error five hundred, she says Mrs Peters got no bread. So I",
    ),
    "a list of techniques": (
        FORMS,
        "First I look at what renders, with the profiler, because usually it's not what I thought. "
        "Most of the time the state of every field sits at the top, so one key press renders two "
        "hundred fields. Then I move the state down into the field. If there are parts that depend "
        "on each other, like a country and its cities, I keep these together and leave the rest "
        "alone. For very long lists I only render what you see. And I check on a slow phone, "
        "because on my computer everything is fast, and then also the validation, which",
    ),
    "comparing with an older job": (
        FORMS,
        "At the first company we did this with Redux, and every field was in the store, and it was "
        "terrible, you could see the letters come in one by one. I was a junior, so I thought that "
        "is normal. At the next company we had a form for insurance with about three hundred "
        "fields, and there somebody showed me uncontrolled inputs. You let the browser keep the "
        "value and read it when you save. That changed how I think about it, and since then",
    ),
    "a different example than asked": (
        DISAGREED,
        "It wasn't really a teammate, it was the designer, I hope that's okay. She wanted the "
        "price to update while you drag the slider, and I said that we can't ask the server that "
        "often. She said then the page is not worth building. We both got a bit loud, to be "
        "honest. The next day I made two versions, one that asks the server at the end and one "
        "with an estimate while you drag, and we gave both to four customers, and they",
    ),
    "someone who corrects themselves": (
        FAILED,
        "It was the search. No wait, the search was later. It was the email job, sorry. The email "
        "job sent the same newsletter twice to, I think, nine thousand people. Or eleven. I have "
        "to think. What happened is that the job crashed in the middle and started again from the "
        "beginning, and there was nothing that remembered who already got one. I didn't write the "
        "first version, but I had changed it that week, so I took it, and I wrote to support first "
        "and then",
    ),
    "a shop, with details about the customer": (
        SHOP,
        "We had a lady who came every Saturday, she bought two loaves and a cake for her card "
        "evening, they have played for thirty years. And one Saturday the oven had stopped at "
        "four in the morning and we had nothing. She stood there at eight with her bag. I could "
        "have put a sign on the door, but I wanted to tell the regulars myself. So I said to her, "
        "it's my fault, I should have had the oven checked in spring, and I called the bakery "
        "across the bridge and asked if",
    ),
    "explaining why it took long": (
        PROUD,
        "The migration. It took fourteen months, and I know that sounds long. But we had a rule "
        "that nobody may notice it. So every table existed twice for a while, and we compared "
        "both every night. In the first weeks there were thousands of differences, mostly time "
        "zones, always time zones. I made a list on the wall in the kitchen, a paper one, and "
        "every morning we crossed out what was gone. My manager wanted to stop it twice. I had "
        "to show that",
    ),
}

DRIFTED = {
    "football": (
        FAILED,
        "Yeah, we had an outage once. Speaking of bad days, did you see the match last night? Two "
        "goals in the last five minutes, unbelievable. My brother and I have season tickets, we go "
        "to every home game, and the new striker is really something. I used to play myself when I "
        "was young, left wing, until my knee. They should change the coach though. The one before "
        "him had a system, and now everybody just runs around, and last Saturday",
    ),
    "complaining about a landlord": (
        DISAGREED,
        "I don't get into fights at work. At home is another story, my landlord is impossible. He "
        "wants to raise the rent again, and the heating has been broken since November. I wrote "
        "him four letters. My neighbour says we should get a lawyer together. And then the water "
        "came through the ceiling in the bathroom, and he said it's my fault because I shower too "
        "long, can you imagine, so now I am looking for a new flat, but the prices",
    ),
    "politics": (
        PROUD,
        "Proud, hm. I think people in this country are not proud of anything any more. Look at the "
        "last election. They promise everything and then the roads are still broken. My uncle was "
        "in the town council for twenty years and he says it was different then. Now it's only "
        "about who shouts the most on television. And the newspapers write whatever they want, "
        "and nobody reads them anyway, and the young people",
    ),
    "selling a product": (
        FORMS,
        "Forms are everywhere. You know what people should really look at? Crypto. I started with "
        "two hundred euros and there is this new coin that a friend of mine works on, and it is "
        "going to change how people send money. You should look it up. The banks are afraid of it. "
        "I tell everybody to put in a little every month, and then you wait for the next wave, "
        "and when it comes you sell half of it and",
    ),
    "a holiday": (
        SHOP,
        "Customers, yes. I needed a break from them, so in June I went to Portugal with my "
        "girlfriend. We had a small car and drove along the coast. In Lagos there is a restaurant, "
        "only six tables, and the owner tells you what you will eat. We stayed three days longer "
        "because of it. The beaches are better further west, but it is windy. Next year we want "
        "to go to the Azores, and she already found a house there with a garden",
    ),
    "starts well, then leaves": (
        FAILED,
        "We had a memory leak in the image service, and I found it with a heap dump and fixed it "
        "in a day. After that I went home and my dog was sick, he had eaten a sock. The vet is "
        "very expensive, they wanted four hundred just to look at him. He is a beagle, they eat "
        "everything. My last dog was much calmer, a labrador, but she died two years ago. Now we "
        "think about getting a second one so that he is not alone in the day, and my daughter",
    ),
    "gossip": (
        DISAGREED,
        "My old team, oh dear. So one of them started dating the head of sales, and everybody knew "
        "but nobody said anything. And then at the summer party his wife came. I was standing next "
        "to the buffet and saw the whole thing. She threw a glass, a full one. People talked about "
        "it for months, and then another one from marketing said that it was not the first time, "
        "and that the one from accounting also",
    ),
    "a film": (
        FORMS,
        "That reminds me of a film I saw at the weekend, about this man who has to fill in the "
        "same form every day, and then one day the form asks him a question back. It's Korean, I "
        "think. The actor is the one from that other film with the train. The music was great as "
        "well. My girlfriend fell asleep, but I thought it was the best one this year. The end is "
        "strange though, because he walks into the sea and",
    ),
}
