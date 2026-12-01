"""Frozen confirm-only experiment; production Quiz stays unchanged until blind passes."""

from dataclasses import replace

from bca.lite.quiz import QuizPlugin


class Method3Quiz(QuizPlugin):
    def plan(self, image_size):
        return tuple(
            replace(r, method=3) if r.key == "confirm" else r for r in super().plan(image_size)
        )
