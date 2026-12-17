// Reads and writes the records of an EJDB 1 database, for the tests.
//   ejdb_records dump <database> <collection>    writes all records as JSON to the standard output
//   ejdb_records put  <database> <collection>    adds one record for each JSON line of the standard input
#include <cstdlib>
#include <iostream>
#include <string>
#include <ejdb/ejdb.h>

int main(int argc, char** argv)
{
    const std::string command = argc > 1 ? argv[1] : "";
    if (argc != 4 || (command != "dump" && command != "put")) {
        std::cerr << "usage: ejdb_records dump|put <database> <collection>" << std::endl;
        return 2;
    }
    const bool put = command == "put";

    EJDB* db = ejdbnew();
    if (!ejdbopen(db, argv[2], put ? (JBOWRITER | JBOCREAT) : JBOREADER)) {
        std::cerr << "cannot open " << argv[2] << ": " << ejdberrmsg(ejdbecode(db)) << std::endl;
        return 1;
    }
    EJCOLL* collection = put ? ejdbcreatecoll(db, argv[3], nullptr) : ejdbgetcoll(db, argv[3]);
    if (!collection) {
        std::cerr << "no collection " << argv[3] << std::endl;
        return 1;
    }

    int result = 0;
    if (put) {
        std::string line;
        while (std::getline(std::cin, line)) {
            bson* record = json2bson(line.c_str());
            bson_oid_t oid;
            if (!record || !ejdbsavebson(collection, record, &oid)) {
                std::cerr << "record not saved: " << line.substr(0, 100) << std::endl;
                result = 1;
            }
            if (record)
                bson_del(record);
        }
    }
    else {
        bson query;
        bson_init_as_query(&query);
        bson_finish(&query);
        EJQ* q = ejdbcreatequery(db, &query, nullptr, 0, nullptr);
        uint32_t count = 0;
        EJQRESULT records = ejdbqryexecute(collection, q, &count, 0, nullptr);
        for (int i = 0; i < ejdbqresultnum(records); ++i) {
            int size = 0, length = 0;
            char* text = nullptr;
            const void* data = ejdbqresultbsondata(records, i, &size);
            if (bson2json(static_cast<const char*>(data), &text, &length) == BSON_OK)
                std::cout << text << "\n";
            free(text);
        }
        ejdbqresultdispose(records);
        ejdbquerydel(q);
        bson_destroy(&query);
    }
    ejdbclose(db);
    ejdbdel(db);
    return result;
}
