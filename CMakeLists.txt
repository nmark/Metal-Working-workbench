set(Namespace_SRCS
        freecad/metal_working/init_gui.py
        freecad/metal_working/__init__.py
        freecad/metal_working/my_numpy_function.py
        freecad/metal_working/version.py
        freecad/metal_working/resources/cool.svg
        freecad/metal_working/resources/translations/metal_working_es-ES.qm
        freecad/metal_working/resources/translations/metal_working_es-ES.ts
)

SOURCE_GROUP("" FILES ${Namespace_SRCS})

ADD_CUSTOM_TARGET(SEARCHBAR ALL
        SOURCES ${Namespace_SRCS}
)

fc_copy_sources(SEARCHBAR "${CMAKE_BINARY_DIR}/Mod/MetalWorking" ${Namespace_SRCS})

INSTALL(
    FILES
        ${Namespace_SRCS}
    DESTINATION
        Mod/SearchBar
)
