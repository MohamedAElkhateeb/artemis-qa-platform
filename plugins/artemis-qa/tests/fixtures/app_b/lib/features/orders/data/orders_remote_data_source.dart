class OrdersRemoteDataSource {
  Future<void> list() async {
    final url = 'Orders/List?page=1';
    await dio.get(url);
  }

  Future<void> details(int id) async {
    final url = 'Orders/Details?orderId=$id';
    await dio.get(url);
  }

  Future<void> cancel(int id) async {
    await dio.post('Orders/Cancel', data: {'orderId': id});
  }
}
