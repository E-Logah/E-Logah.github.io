// database_setup.js - one-time hardening of the "aac" database.
// CS 499 Enhancement Three: Databases - Ernest Logah
//
// Run as an administrator in mongosh:
//   mongosh -u <admin> -p --authenticationDatabase admin database_setup.js
//
// What it does:
//   1. Adds a $jsonSchema validator so the server itself rejects bad documents,
//      even if a client skips the Python validation.
//   2. Creates the indexes the dashboard queries rely on.
//   3. Replaces the single all-powerful account with two least-privilege roles:
//        aacDashboard - read only (the public dashboard)
//        aacEditor    - read/insert/update/delete on animals only, no drop,
//                       no index or user management

const db_ = db.getSiblingDB("aac");

// ---------------------------------------------------------------- 1. schema
db_.runCommand({
  collMod: "animals",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["animal_id", "animal_type", "breed"],
      properties: {
        animal_id:   { bsonType: "string", maxLength: 256 },
        animal_type: { bsonType: "string", maxLength: 256 },
        breed:       { bsonType: "string", maxLength: 256 },
        name:        { bsonType: ["string", "null"], maxLength: 256 },
        sex_upon_outcome: { bsonType: ["string", "null"] },
        age_upon_outcome_in_weeks: { bsonType: ["double", "int", "long", "null"], minimum: 0 },
        location_lat:  { bsonType: ["double", "int", "null"], minimum: -90,  maximum: 90 },
        location_long: { bsonType: ["double", "int", "null"], minimum: -180, maximum: 180 }
      }
    }
  },
  // "moderate" checks inserts and any update to an already-valid document,
  // without failing on legacy rows imported from the CSV.
  validationLevel: "moderate",
  validationAction: "error"
});

// --------------------------------------------------------------- 2. indexes
db_.animals.createIndex(
  { animal_type: 1, sex_upon_outcome: 1, breed: 1, age_upon_outcome_in_weeks: 1 },
  { name: "rescue_filter_idx" }
);
db_.animals.createIndex({ animal_id: 1 }, { name: "animal_id_idx" });
db_.animals.createIndex({ breed: 1 }, { name: "breed_idx" });

// ------------------------------------------------- 3. least-privilege roles
if (!db_.getRole("aacDashboard")) {
  db_.createRole({
    role: "aacDashboard",
    privileges: [{ resource: { db: "aac", collection: "animals" }, actions: ["find"] }],
    roles: []
  });
}
if (!db_.getRole("aacEditor")) {
  db_.createRole({
    role: "aacEditor",
    privileges: [{
      resource: { db: "aac", collection: "animals" },
      actions: ["find", "insert", "update", "remove"]
    }],
    roles: []
  });
}

// Passwords are prompted for, never written in this file.
if (!db_.getUser("dashboard_reader")) {
  db_.createUser({ user: "dashboard_reader", pwd: passwordPrompt(), roles: ["aacDashboard"] });
}
if (!db_.getUser("aac_editor")) {
  db_.createUser({ user: "aac_editor", pwd: passwordPrompt(), roles: ["aacEditor"] });
}

// --------------------------------------------------------------- verify
printjson(db_.animals.getIndexes().map(i => i.name));
printjson(
  db_.animals.find({
    animal_type: "Dog",
    sex_upon_outcome: "Intact Female",
    breed: { $in: ["Labrador Retriever Mix", "Chesapeake Bay Retriever", "Newfoundland"] },
    age_upon_outcome_in_weeks: { $gte: 26, $lte: 156 }
  }).explain("executionStats").executionStats
);
