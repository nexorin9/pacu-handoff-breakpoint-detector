"""
SPC EWMA控制图引擎
给定时间序列数据，计算EWMA统计量，与控制限比较，检测趋势断崖
"""

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass
class EWMAResult:
    """EWMA检测结果"""

    ewma_values: list[float]
    ucl: float  # Upper Control Limit
    lcl: float  # Lower Control Limit
    anomaly_indices: list[int]  # 超出控制限的异常点索引


class EWMAEngine:
    """EWMA控制图引擎"""

    def __init__(self, lambda_param: float = 0.3, k: float = 3.0):
        """
        初始化EWMA引擎

        Args:
            lambda_param: EWMA平滑系数 (0 < lambda <= 1)，越小越关注历史数据
            k: 控制限参数，通常取3
        """
        self.lambda_param = lambda_param
        self.k = k

    def compute_ewma(self, data: list[float]) -> list[float]:
        """
        计算EWMA统计量序列

        Args:
            data: 输入时间序列

        Returns:
            EWMA统计量序列
        """
        if len(data) == 0:
            return []

        ewma = [data[0]]
        for i in range(1, len(data)):
            ewma.append(self.lambda_param * data[i] + (1 - self.lambda_param) * ewma[i - 1])
        return ewma

    def compute_control_limits(self, data: list[float], ewma_values: list[float]) -> tuple[float, float]:
        """
        基于历史数据std计算控制限

        Args:
            data: 原始数据序列
            ewma_values: EWMA统计量序列

        Returns:
            (UCL, LCL) 控制限
        """
        if len(data) < 2:
            std = 1.0
        else:
            std = np.std(data, ddof=1)

        # EWMA控制限公式: UCL/LCL = mu +- k * sigma * sqrt(lambda / (2 - lambda))
        mu = np.mean(data)
        adjustment = self.k * std * np.sqrt(self.lambda_param / (2 - self.lambda_param))

        return mu + adjustment, mu - adjustment

    def detect_anomalies(self, data: list[float]) -> EWMAResult:
        """
        EWMA异常检测主函数

        Args:
            data: 输入时间序列

        Returns:
            EWMAResult包含EWMA值、控制限、异常点列表
        """
        if len(data) < 3:
            return EWMAResult(ewma_values=[], ucl=0, lcl=0, anomaly_indices=[])

        ewma_values = self.compute_ewma(data)
        ucl, lcl = self.compute_control_limits(data, ewma_values)

        # 找出超出控制限的异常点
        anomaly_indices = [
            i for i, val in enumerate(ewma_values) if val > ucl or val < lcl
        ]

        return EWMAResult(
            ewma_values=ewma_values,
            ucl=ucl,
            lcl=lcl,
            anomaly_indices=anomaly_indices,
        )

    def get_visualization_data(self, data: list[float]) -> dict[str, Any]:
        """
        获取可视化数据（用于HTML图表）

        Returns:
            包含原始数据、EWMA值、控制限的字典
        """
        if len(data) == 0:
            return {"x": [], "data": [], "ewma": [], "ucl": [], "lcl": [], "anomalies": []}

        ewma_values = self.compute_ewma(data)
        ucl, lcl = self.compute_control_limits(data, ewma_values)
        anomaly_indices = [
            i for i, val in enumerate(ewma_values) if val > ucl or val < lcl
        ]

        return {
            "x": list(range(len(data))),
            "data": data,
            "ewma": ewma_values,
            "ucl": [ucl] * len(data),
            "lcl": [lcl] * len(data),
            "anomalies": anomaly_indices,
        }
