find_package(Python3 COMPONENTS Interpreter)

if(NOT Python3_FOUND)
    message(STATUS "Python 3 not found: the tests are not added")
    return()
endif()

if(BUILD_FIT AND USE_OLD_EJDB)
    add_test(NAME gemfits COMMAND Python3::Interpreter ${CMAKE_CURRENT_SOURCE_DIR}/test_gemfits.py)
    set_tests_properties(gemfits PROPERTIES ENVIRONMENT "GEMFITS=$<TARGET_FILE:gem-fits>")
endif()

add_test(NAME qmake COMMAND Python3::Interpreter ${CMAKE_CURRENT_SOURCE_DIR}/test_qmake.py)
