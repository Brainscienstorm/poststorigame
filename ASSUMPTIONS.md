# PostStori implementation notes

- The Flask/Python constraint replaces the handoff’s React, TypeScript, Vite, and localStorage design. Dynamic screens use server-rendered forms, with CSS for setup and animation.
- Games are shared on one local machine through one active save. Completed results live only in process memory until a new game or shutdown.
- Every new project takes two different skills from its field, one Money Skill, and one Management Skill. A Build move uses all four cards at once from one player or two consenting contributors. Declining a direct build leaves the active player's move available. An offer to buy a skill costs a move when sent, including if a build counteroffer is accepted or the offer is declined.
- Short Game limits new builds to one per industry so its exact total is four. Full Game unlocks the second project in each industry. Existing saves resume as Short Games and keep any previously completed second projects.
- Life Events use the existing instant offer flow. Trade and build offers are always resolved before play continues. The Extra Move card gives the active player three moves for that turn.
- Each committed card is one of four ownership stars. An unfinished project’s contributions are vulnerable to skill loss until the whole project is finished. Team Player counts completed projects with multiple contributors. Builder awards one point per contributed skill plus two per finished project the player helped build.
- All draws sample the remaining physical supply. Trades use skills in another player's hand. Change Plans still exchanges for a random skill from a different field or the general supply.
- On first load, an older save converts to the new recipe. Completed projects keep their valid contributions and ownership. Cards from incomplete projects return to their contributors’ hands, with overflow returned to the supply.
- Skills labeled “Building Engines” in the Car Factory and Airplane piles keep their original specialization for building. Named Skill events match the displayed skill name across the active piles.
- For a lap and square effect on the same roll, resolve the lap reward first.
- Multiplayer prizes are scored independently. Players who tie for a positive top score share the prize, and a player can win multiple prizes. Best Negotiator counts accepted price and build counteroffers. A solo player sees their achievements without a competitive category.
- Coin balances start at zero. Older games get zero coins when first upgraded and keep completed projects, including any that used matching copies of a specialized skill under the old rules. There are no retroactive paydays.
