// Reads and writes the records of an EJDB 1 database, for the tests.
//   ejdb_records dump <database> <collection>    writes each record as one JSON line to the standard output
//   ejdb_records put  <database> <collection>    adds one record for each JSON line of the standard input
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <string>
#include <ejdb/ejdb.h>

static void write_string(const char* text)
{
    std::cout << '"';
    for (; *text; ++text) {
        const unsigned char c = *text;
        if (c == '"' || c == '\\')
            std::cout << '\\' << *text;
        else if (c < 0x20) {
            char code[8];
            std::snprintf(code, sizeof code, "\\u%04x", c);
            std::cout << code;
        }
        else
            std::cout << *text;
    }
    std::cout << '"';
}

// bson2json of EJDB writes only 6 decimals, so the numbers are written here with all digits.
static bool write_json(bson_iterator* it, bool array)
{
    std::cout << (array ? '[' : '{');
    bson_type type;
    for (bool first = true; (type = bson_iterator_next(it)) != BSON_EOO; first = false) {
        if (!first)
            std::cout << ',';
        if (!array) {
            write_string(bson_iterator_key(it));
            std::cout << ':';
        }
        char text[40];
        bson_iterator sub;
        switch (type) {
        case BSON_DOUBLE: {
            std::snprintf(text, sizeof text, "%.17g", bson_iterator_double(it));
            std::string number = text;
            if (number.find_first_of(".en") == std::string::npos)
                number += ".0";  // stays a double
            std::cout << number;
            break;
        }
        case BSON_INT:
        case BSON_LONG:
            std::cout << bson_iterator_long(it);
            break;
        case BSON_BOOL:
            std::cout << (bson_iterator_bool(it) ? "true" : "false");
            break;
        case BSON_NULL:
            std::cout << "null";
            break;
        case BSON_STRING:
            write_string(bson_iterator_string(it));
            break;
        case BSON_OID:
            bson_oid_to_string(bson_iterator_oid(it), text);
            write_string(text);
            break;
        case BSON_OBJECT:
        case BSON_ARRAY:
            bson_iterator_subiterator(it, &sub);
            if (!write_json(&sub, type == BSON_ARRAY))
                return false;
            break;
        default:
            std::cerr << "type " << type << " of " << bson_iterator_key(it) << " is not supported" << std::endl;
            return false;
        }
    }
    std::cout << (array ? ']' : '}');
    return true;
}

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
            int size = 0;
            bson_iterator it;
            bson_iterator_from_buffer(&it, static_cast<const char*>(ejdbqresultbsondata(records, i, &size)));
            if (!write_json(&it, false))
                result = 1;
            std::cout << "\n";
        }
        ejdbqresultdispose(records);
        ejdbquerydel(q);
        bson_destroy(&query);
    }
    ejdbclose(db);
    ejdbdel(db);
    return result;
}
