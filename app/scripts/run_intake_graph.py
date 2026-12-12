import json

from app.agents.graphs.intake_graph import (
    build_intake_graph,
    create_initial_state,
)


def main():

    # Build and compile the graph.
    graph = build_intake_graph()

    # Input received from a hypothetical user.
    initial_state = create_initial_state(
        question=(
            "   Show    me   the North   pipeline.   "
        )
    )

    print("\nINITIAL STATE")

    print(
        json.dumps(
            initial_state,
            indent=4,
        )
    )

    # Execute the compiled graph.
    result = graph.invoke(
        initial_state
    )

    print("\nFINAL STATE")

    print(
        json.dumps(
            result,
            indent=4,
        )
    )

    print("\nEXECUTION FLOW")

    print(
        " -> ".join(
            result["execution_steps"]
        )
    )

    print("\nGRAPH STRUCTURE")

    print(
        graph.get_graph().draw_mermaid()
    )


if __name__ == "__main__":

    main()