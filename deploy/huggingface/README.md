---
title: TaskFoundry
emoji: 🏭
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: true
short_description: AI writes coding tasks; ten checks decide which ship.
---

# TaskFoundry

Team Sunshine's entry for Track 1 (Coding Task Factory) of the Innodata AI Hackathon.

The page opens on our recorded run: 38 tasks proposed by Gemini, 15 shipped, 23 rejected with reasons. Open any task to see its requirements, validation evidence, how it was made and the Harbor package.

Press **Start the factory** to run it yourself. With no model key, the factory replays Gemini's recorded answers and runs every check for real here (the tests on unchanged Click, the reference solution, Click's 2,434 tests, the wrong solutions, and the scope charter). Harbor needs Docker, which a Space can't run, so that step is off here; the [repository](https://github.com/mihirphalke1/Innodata-Hackathon) shows how to run it with Harbor.

One batch runs at a time. If someone else started one, the page follows it.
