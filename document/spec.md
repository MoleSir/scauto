# Spec

1. 用户运行程序，给定数据库路径

    ```bash
    scauto <path>
    ```

2. 应用程序加载数据，初始化 Seurat 对象。

3. LLM 推荐过滤需要的参数。

4. Agent 根据 LLM 推荐的参数，执行过滤，并且绘制过滤的效果（如何展示？小提琴图？）

5. 用户决定满意

    - 满意进行步骤 6
    - 不满意输入建议，回到步骤 3（如何设计 Prompt 可以让 LLM 看到用户的反馈的过程）

6. LLM 推荐 Normalize 方法，Agent 执行（这里就不需要用户反馈）

7. 调用 `FindVariableFeatures` 找到 hvg、调用 `ScaleData` 处理数据（这样都使用默认参数即可）

8. 调用 `RunPCA` 获得若干组分（默认参数）

9. LLM 推荐一个 elbow 值（截取多少个 PC）

10. Agent 绘制 elbow 图，给用户展示 LLM 推荐的截断值

11. 用户决定满意

    - 满意进行步骤 12
    - 不满意输入建议，回到步骤 9

12. LLM 推荐一个 K 最近邻值（TODO：不用推荐 K 也可以），

13. Agent 使用推荐的 elbow 值和 k 最近邻值，调用 `FindNeighbors` 

14. LLM 推荐一个 resolution 值

15. Agent 使用推荐的 resolution，调用 `FindClusters` 对细胞进行聚类，调用 `RunUMAP`，展示聚类结果

16. 用户决定满意

    - 满意进行步骤 17
    - 不满意输入建议，回到步骤 14

17. Agent 调用 `FindAllMarkers` 找到每个 cluster 的一组典型细胞

18. LLM 预测每个 cluster 的细胞类型，保存 Seurat 对象