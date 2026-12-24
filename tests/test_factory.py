"""Tests for agent construction and tool selection."""

from unittest import TestCase
from unittest.mock import Mock

from agno.models.base import Model

from app.agents.factory import create_agent
from app.agents.prompts import NEWS_INSTRUCTIONS, RESEARCH_INSTRUCTIONS
from news_agent import create_news_agent


class AgentFactoryTests(TestCase):
    def test_default_research_agent(self):
        model = Mock(spec=Model)
        agent = create_agent(model)
        self.assertIs(agent.model, model)
        self.assertTrue(agent.markdown)
        self.assertFalse(agent.add_datetime_to_context)
        self.assertEqual(agent.instructions, list(RESEARCH_INSTRUCTIONS))
        self.assertIn("get_current_stock_price", agent.tools[0].functions)

    def test_news_agent_and_compatibility_wrapper(self):
        model = Mock(spec=Model)
        for agent in (create_agent(model, news=True), create_news_agent(model)):
            self.assertIs(agent.model, model)
            self.assertEqual(agent.name, "Financial News Agent")
            self.assertTrue(agent.markdown)
            self.assertTrue(agent.add_datetime_to_context)
            self.assertEqual(agent.instructions, list(NEWS_INSTRUCTIONS))
            self.assertEqual(len(agent.tools), 1)
            self.assertEqual(set(agent.tools[0].functions), {"get_company_news"})

    def test_agents_have_separate_tools_and_instructions(self):
        model = Mock(spec=Model)
        first = create_agent(model)
        second = create_agent(model)
        self.assertIsNot(first.tools[0], second.tools[0])
        self.assertIsNot(first.instructions, second.instructions)
