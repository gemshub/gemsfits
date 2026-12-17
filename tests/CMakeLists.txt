find_package(Python3 COMPONENTS Interpreter)

if(NOT Python3_FOUND)
    message(STATUS "Python 3 not found: the tests are not added")
    return()
endif()

if(BUILD_FIT AND USE_OLD_EJDB)
    add_test(NAME gemfits COMMAND Python3::Interpreter ${CMAKE_CURRENT_SOURCE_DIR}/test_gemfits.py)
    set(GEMFITS_TEST_ENV "GEMFITS=$<TARGET_FILE:gem-fits>")
    if(NOT MSVC)
        add_executable(ejdb_records ejdb_records.cpp)
        target_link_libraries(ejdb_records ${EJDB_LIB})
        list(APPEND GEMFITS_TEST_ENV "EJDB_RECORDS=$<TARGET_FILE:ejdb_records>")
    endif()
    set_tests_properties(gemfits PROPERTIES ENVIRONMENT "${GEMFITS_TEST_ENV}")
endif()

add_test(NAME qmake COMMAND Python3::Interpreter ${CMAKE_CURRENT_SOURCE_DIR}/test_qmake.py)
