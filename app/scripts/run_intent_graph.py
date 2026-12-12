from app.agents.graphs.intent_graph import (
    build_day37_graph,
    create_initial_state,
)


def main():
    graph = build_day37_graph()

    questions = [
        "Show me the North pipeline.",
        "What did we book last month?",
        "Which reps are below quota?",
        "What is our discount approval policy?",
        "Delete the inactive accounts.",
        "Write a SQL query to retrieve all customers.",
        "What is the weather tomorrow?",
        "Hello",
        "Tell me about it.",
    ]

    for question in questions:
        result = graph.invoke(create_initial_state(question))

        print("\n" + "=" * 70)
        print(f"QUESTION: {result['question']}")
        print(f"NORMALIZED: {result['normalized_question']}")
        print(f"INTENT: {result['intent']}")
        print(f"REASON: {result['classification_reason']}")
        print(f"ROUTE: {result['route']}")
        print(f"STATUS: {result['status']}")
        print(f"MESSAGE: {result['response_message']}")
        print(f"EXECUTION: {' -> '.join(result['execution_steps'])}")


if __name__ == "__main__":
    main()