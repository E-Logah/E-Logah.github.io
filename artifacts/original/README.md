# CS 340 Client/Server Development: Grazioso Salvare Dashboard

**Author:** Ernest Kofi Logah, Southern New Hampshire University

This repository holds my CS 340 portfolio artifacts:

| File | Description |
|------|-------------|
| `CRUD_Python_Module.py` | Project One: the `AnimalShelter` class that performs create, read, update, and delete operations on the Austin Animal Center (AAC) MongoDB database. |
| `ProjectTwoDashboard.ipynb` | Project Two: the interactive Dash dashboard that lets Grazioso Salvare filter rescue dogs by rescue type and see the results in a data table, a geolocation map, and a breed pie chart. |
| `CS340_Project_Two_README_Ernest_Logah.docx` | Project Two README: purpose, tools, setup steps, screenshots, and challenges. |

The dashboard follows the MVC pattern: MongoDB is the **model** (accessed through the CRUD module), the Dash layout is the **view**, and Dash callbacks are the **controller**.

---

## Module Eight Journal: Reflection

### How do you write programs that are maintainable, readable, and adaptable?

I write maintainable programs by keeping each piece of code focused on one job, giving classes and methods clear names, documenting them, and handling errors in one consistent way. My CRUD Python module from Project One is a good example. All database access lives in one `AnimalShelter` class with four clearly named methods: `create`, `read`, `update`, and `delete`. Each method has a docstring, checks its input (for example, that a query is a dictionary), catches database errors, and returns a predictable result: `True`/`False`, a list of documents, or a count.

The advantage of working this way showed up in Project Two. The dashboard never talks to MongoDB directly. It just creates an `AnimalShelter` object and calls `read()` with a query for the selected rescue type. Because the database logic was already written and tested, I could focus on the dashboard's layout and callbacks, and any change to the database connection only has to be made in one file. In the future, I could reuse the same module for other Python applications that need this data, such as an intake web app, an automated report that runs on a schedule, a script that bulk-updates outcome records, or a REST API. Changing the hardcoded host, database, and collection names into constructor parameters would let it work with almost any MongoDB collection.

### How do you approach a problem as a computer scientist?

I start by making sure I understand the requirements, then break the problem into smaller pieces and build and test each piece before connecting them. For Grazioso Salvare, I first studied the Dashboard Specifications Document and the Austin Animal Center data set. I turned each rescue type (Water, Mountain or Wilderness, and Disaster or Individual Tracking) into an exact MongoDB query based on breed, sex, and age in weeks, and tested each query on its own to confirm it returned the right dogs. I then built the dashboard in layers: the data table first, then the filter options, then the map and the pie chart, connecting each one with a callback and testing it before moving on.

This project was different from earlier assignments because it was a complete client/server application built for a client's stated needs, not a single exercise. I had to think about how the database, the CRUD module, and the user interface fit together, and about how a non-technical user would use the dashboard. In the future, when I build databases for other clients, I would use the same strategies: gather and clarify requirements first, study the real data before designing queries, reuse tested modules instead of rewriting code, create indexes on fields that are queried often, secure access with user accounts and least privilege, and test each feature with the client's own scenarios.

### What do computer scientists do, and why does it matter?

Computer scientists solve problems by designing systems that turn data into something people can use. They analyze a need, design a solution, write and test the software, and make sure it is reliable and secure. This matters because good software saves people time, reduces mistakes, and helps them make better decisions.

My work on this project shows how. Without the dashboard, Grazioso Salvare staff would have to search thousands of animal shelter records by hand to find dogs that fit their training programs. With it, they can choose a rescue type and instantly see every matching dog, where it is located on a map, and the mix of breeds available. That lets them find good candidates faster, spend more time on training, and ultimately put more rescue dogs to work helping people in emergencies.
