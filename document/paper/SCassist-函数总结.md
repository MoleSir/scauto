# SCassist 总结

![image-20250923144204584](./pics/SCassist-函数总结/image-20250923144204584.png)

1. `analyze_quality`：给定数据库的信息，让 LLM 推荐一组合适的过滤参数
2. 用推荐的过滤参数调用 `subset`，过滤部分 cell
3. `recommend_normalization`：给定数据库信息，让 LLM 推荐一个 NormalizeData 方法
4. 用推荐的 Normalize 调用 `NormalizeData` 处理数据、调用 `FindVariableFeatures` 找到 hvg、调用 `ScaleData` 处理数据
5. 调用 `RunPCA` 获得若干组分
6. `recommend_pcs`：给定 `RunPCA` 各组分的占比等，让 LLM 推荐一个 elbow 值（截取多少个 PC）
7. （可选）`analyze_veriable_features`
8. （可选）`analyze_pcs`：
9. `recommend_k`：给定 PC 的数量等参数，让 LLM 推荐一个 K 最近邻值
10. 使用推荐的 elbow 值和 k 最近邻值，调用 `FindNeighbors` 
11. `recommend_resolution`：给定一些信息，让 LLM 推荐一个 resolution 值
12. 使用推荐的 resolution，调用 `FindClusters` 对细胞进行聚类
13. 使用推荐的 elbow 值调用 `RunUMAP`
14. 调用 `FindAllMarkers` 找到每个 cluster 的一组典型细胞
15. `analyze` & `annotate`：预测每个 cluster 的细胞类型

